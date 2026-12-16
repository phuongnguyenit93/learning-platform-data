# Designing Representative Sample Datasets and Design Evaluation Criteria

> **Chapter:** Problem Analysis  
> **Module:** Data Oriented Programming (DOP) — designing data with clear contracts and transformations separated from state; evaluating both clarity and performance across data layouts, locality, ECS, batch processing, and SIMD.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Define a **workload** (set of real operations) and write a **data contract** before constructing sample datasets.
2. Design representative sample datasets across shape, volume, distribution, sparsity/density, lifecycle, and edge cases.
3. Generate reproducible synthetic data using a seed while verifying that sample data never violates invariants.
4. Distinguish **correctness test datasets**, **benchmark datasets**, and **stress/anomaly datasets**.
5. Establish design evaluation criteria spanning correctness, runtime, latency, throughput, memory, conversion cost, and maintainability.
6. Set up fair experiments comparing representations such as record arrays (AoS), columns (SoA), batching approaches, or ECS without drawing conclusions from a single number.

## 2. Start with the Question: Which Data and Which Operations?

A data design only has meaning in its **usage context**. An array of one million records can be accessed in many ways:

- Scanning every record to compute a sum.
- Looking up one record by identifier.
- Reading only two numeric fields while ignoring all others.
- Continuously updating a small subset of records.
- Grouping by keys with a skewed distribution.
- Receiving data as a stream, processing in batches, then writing outputs.

These operations can lead to vastly different structures and layouts. Therefore, before timing code, write down **inputs**, **transformations**, **outputs**, **validity rules**, and **access patterns**.

Running example: a service processing **order line items**. Each line item has:

- `id`: unique identifier within the dataset under consideration.
- `skuId`: integer product SKU.
- `quantity`: positive integer quantity.
- `unitPriceVnd`: unit price in VND, non-negative integer.
- `active`: whether the line item counts toward the current total.

First business requirement: compute the total amount of active line items.

\[
T = \sum_{i=1}^{N}
\begin{cases}
q_i \times p_i & \text{when active}_i \\
0 & \text{when not active}_i
\end{cases}
\]

Where `q_i` and `p_i` are the quantity and unit price of line `i`, respectively.

Whether implemented in AoS or SoA, the result for the same set of records **must be identical** when semantics, numeric domains, and calculation rules are preserved. This is a mandatory gate before comparing performance.

## 3. What Is a Representative Dataset?

A **representative dataset** is a collection of data capturing the input traits the system will encounter for the question under evaluation. Representativeness does not mean copying every production record; it means preserving the characteristics **that can alter behavior or design outcomes**.

A dataset of just 1,000 uniformly random lines with small values and no edge cases is handy for verifying basic math. Yet it is insufficient to judge performance when production holds millions of lines, repeated product SKUs, and concurrent updates.

Four dimensions to consider:

| Dimension | Question | Example |
| --- | --- | --- |
| **Shape** | Which fields exist; which are optional; how are they related? | Flat record; nested discount details; multiple line variants |
| **Scale** | How many elements, size per element, distinct key count? | 100, 100,000, or 1 million lines; 500 vs. 20,000 SKUs |
| **Distribution** | Are values and keys distributed uniformly? | 80% of lines belong to 1% hot SKUs; many zero prices; many near-limit values |
| **Lifecycle / access** | How are items read, written, added, deleted, and reused? | Batch scans, status updates, appending new lines, deleting after expiration |

A sample dataset may represent **one operation** without representing the whole system. For instance, an SoA dataset is a strong candidate for contiguous numeric column scans, yet gives too little insight for looking up a single order and rendering all its fields.

### 3.1. Sample Quality Depends on the Research Question

Before generating data, write one or more testable hypotheses:

- **Hypothesis A:** For tasks reading only `quantity`, `unitPriceVnd`, and `active` across one million lines, SoA can reduce unrelated bytes read compared to some record-based storage formats.
- **Hypothesis B:** For tasks looking up and updating one line by `id`, an indexed representation may matter more than AoS vs. SoA.
- **Hypothesis C:** For continuously growing streams, batching can boost throughput while increasing wait latency for the first item in a batch.
- **Hypothesis D:** For computations over many entities sharing components, ECS can organize queries and loops cleanly; weigh gains against component-management overhead.

These hypotheses guide profile selection, metrics, and comparison conditions directly.

## 4. Step 1 — Define the Sample Contract and Invariants

To generate meaningful data, first specify what **valid** data looks like. For the line-item example:

| Attribute | Illustrative Problem Contract | Why Needed |
| --- | --- | --- |
| `id` | Unique integer in set, starting from 1 | Lookups and matching identical lines |
| `skuId` | Integer from 1 to `skuCount` | Controls distinct key count and hot-key skew |
| `quantity` | Integer from 1 to 100 | Avoids negative numbers, floats, and unrealistic values for the example |
| `unitPriceVnd` | Integer from 0 to 200,000 | Represents VND without fractional units; covers zero-price cases |
| `active` | Boolean | Clearly defines summation filter condition |
| Computed total | Must not exceed JavaScript safe integer range | AoS/SoA results can be compared exactly |

The bounds 100 and 200,000 are **illustrative assumptions for this example**, not universal retail rules. In real projects, bounds come from contracts, observed data, and business rules.

Separate two layers:

1. **Untrusted input:** may have wrong types, missing fields, out-of-range values, or unknown keys. This layer requires validation and error responses.
2. **Validated data for compute kernels:** satisfies invariants; suitable for measuring pure algorithm or processing-loop performance.

Never mix contract-invalid data randomly into compute-kernel benchmarks unless the benchmark's goal is specifically **measuring validation or error-handling cost**.

### 4.1. Contracts Also Cover Semantics

Specify:

- Whether total price is **before or after discounts**, and whether taxes/fees are included.
- `active=false` means "excluded from total", not "quantity equals 0".
- Can two lines share the same `skuId`? In this example, **yes**, because `id` is the unique identifier.
- Does line order affect the output? With safe integer sums, totals are order-independent; with transformations rounding at every step, order and rounding rules can matter.

Data with valid types yet wrong semantics still causes benchmarks to misjudge designs.

## 5. Step 2 — Build a Data Profile Matrix

A single dataset easily hides bad cases. Use a **matrix of profiles** covering the scenarios you need to measure.

| Profile | Example Scale | Data Distribution | Purpose |
| --- | ---: | --- | --- |
| **Tiny / smoke** | 10–100 lines | Few SKUs, clear values | Verify outputs by hand; catch basic bugs |
| **Typical** | 100,000 lines | Distribution close to expected usage | Measure common workloads |
| **Peak** | 1,000,000 lines | Same rules, larger scale | Measure throughput, allocations, memory pressure |
| **Skewed** | 1,000,000 lines | E.g., 80% of lines in 1% of SKUs | Evaluate grouping, lookups, hot keys |
| **Boundary (valid)** | From few lines to large scale | Values near lower/upper bounds, empty, or price 0 when allowed | Catch overflows, domain mix-ups, divide-by-zero, index bugs |
| **Mutation** | By entity and update count | Many random updates, batch inserts/deletes | Measure index and structure maintenance cost |

Numbers in the table are **illustrative inputs**—replace them with real measurements or explicitly recorded assumptions from your system.

### 5.1. Do Not Vary Element Count Alone

A 1-million-line dataset might have 1 million distinct SKUs or only 100 SKUs. Both share `N`, yet grouping by `skuId` behaves completely differently:

- Few SKUs: heavy hits on the same counters; small grouped output.
- Many SKUs: larger grouping table; more scattered accesses and allocations.
- Heavily skewed SKUs: hot groups update constantly, risking contention under parallel execution.

Similarly, a stream of 100,000 lines/sec can arrive steadily or in short bursts. The burst case stress-tests queues and backpressure.

### 5.2. Distinguish Empty Data from Invalid Data

If the contract permits an empty line collection, the sum is 0. If the contract requires at least one line, an empty collection belongs in **input-rejection tests**, not valid inputs for calculation benchmarks.

Edge cases worth testing:

- Single line item.
- All `active=false`.
- All `unitPriceVnd=0`.
- One SKU across every line.
- Every SKU distinct.
- Values near integer limits or typed-array limits.
- Lines arriving in arbitrary order.
- Insertions/deletions changing element counts between runs.
- For event streams: late records, duplicates, out-of-order arrivals, and backfill bursts.

**Do not cram every scenario into one dataset.** Small, targeted datasets make bugs easier to reproduce and attribute to root causes.

## 6. Step 3 — Choose Data Sources and Ensure Reproducibility

Three common preparation sources:

| Source | Strengths | Limitations |
| --- | --- | --- |
| **Properly sanitized real data** | Captures observed distributions, missingness, correlations, and burst peaks | May hold sensitive info; past traffic does not guarantee future traffic |
| **Rule-based synthetic data** | Easy to reproduce, craft boundaries, control scale and skew | Can miss correlations or rare phenomena if modeled too simply |
| **Small handwritten data** | Easy to verify by hand and craft exact failure cases | Does not represent throughput or memory costs at large scale |

In practice, combine them: handwritten data for pass/fail checks, synthetic data for controlled benchmarks, and distributions calibrated from real observations where authorized.

For reproducibility, record at least:

- **Generator rule version** and **seed**.
- Profile, element count, distinct key count, hot-key ratio, and value domains.
- Normalization steps and how invalid items are handled.
- Ordering or shuffling rules.
- Code version, runtime, hardware specs, and benchmark command.

Simply writing "used random data" is insufficient, as two runs can receive datasets with starkly different traits.

### 6.1. Caution with Production Data

When using real data, obtain proper authorization and protect sensitive fields; simple anonymization may fail if remaining fields can be combined to re-identify individuals. Prefer aggregate statistical profiles (distributions, percentiles, null rates, correlations, burst shapes) to drive synthetic generators whenever copying raw records is unnecessary.

## 7. Code Example: Seeded Generator with Distribution Profiles

The TypeScript snippet below creates **valid** line items in two modes: near-uniform and skewed-key distribution. It requires no external libraries. The seeded pseudorandom generator serves **reproducible benchmarks**, not cryptographic use.

```ts
type Line = Readonly<{
  id: number;
  skuId: number;
  quantity: number;
  unitPriceVnd: number;
  active: boolean;
}>;

type Profile = "uniform" | "skewed";

function makeRandom(seed: number): () => number {
  if (!Number.isInteger(seed) || seed === 0) {
    throw new Error("seed must be a non-zero integer");
  }

  let state = seed >>> 0;
  if (state === 0) {
    throw new Error("seed must have a non-zero 32-bit representation");
  }

  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    state >>>= 0;
    return state / 4294967296; // [0, 1)
  };
}

function generateLines(
  count: number,
  skuCount: number,
  seed: number,
  profile: Profile
): Line[] {
  if (
    !Number.isSafeInteger(count) || count < 0 ||
    !Number.isSafeInteger(skuCount) || skuCount < 1 ||
    count > 1_000_000
  ) {
    throw new Error("count or skuCount outside example bounds");
  }

  const random = makeRandom(seed);
  const hotSkuCount = Math.max(1, Math.ceil(skuCount * 0.01));
  const lines: Line[] = [];

  for (let i = 0; i < count; i++) {
    const chooseHot =
      profile === "skewed" && random() < 0.8;
    const skuRange = chooseHot ? hotSkuCount : skuCount;

    lines.push({
      id: i + 1,
      skuId: 1 + Math.floor(random() * skuRange),
      quantity: 1 + Math.floor(random() * 100),
      unitPriceVnd: Math.floor(random() * 200001),
      active: random() < 0.9
    });
  }

  return lines;
}

const typical = generateLines(100_000, 2_000, 2026, "uniform");
const skewed = generateLines(100_000, 2_000, 2026, "skewed");
```

**Generator design notes:**

- Identical parameters and seed produce the exact same output sequence under the same logic.
- `id` has no duplicates; `quantity` is in 1–100; `unitPriceVnd` is in 0–200,000; `active` is boolean.
- `skewed` mode gives ~80% chance of picking from the "hot" group of the first 1% of SKUs; the remaining 20% can still pick hot SKUs. Thus **the actual hot-group share averages at least ~80%**, not strictly 80%.
- `count` is capped in the example to prevent accidental huge allocations. Real RAM limits depend on runtime and object layout.
- This generator varies only `skuId` distribution; quantity, price, and active flag follow simple rules. It **does not model** correlations such as bestsellers having different prices or activity changing over time.

Note: When validating multiple profiles with the same seed, still record each profile explicitly; "same seed" does not mean `uniform` and `skewed` datasets share field-for-field matching records.

### 7.1. Adding Deterministic Boundary Cases

Random data rarely guarantees rare edge cases appear. Use a handwritten set:

```ts
const boundaryCases: ReadonlyArray<Line[]> = [
  [], // Valid only if the contract allows empty sets
  [
    { id: 1, skuId: 1, quantity: 1,
      unitPriceVnd: 0, active: true }
  ],
  [
    { id: 1, skuId: 1, quantity: 100,
      unitPriceVnd: 200000, active: true },
    { id: 2, skuId: 1, quantity: 1,
      unitPriceVnd: 15000, active: false }
  ]
];
```

In the third set, the total must be 20,000,000 VND because inactive lines are excluded. Fixed values with hand-verified answers catch filtering or multiplication bugs immediately.

### 7.2. Contract-Invalid Data Needs a Separate Suite

A parser/validator test suite might include:

```json
[
  {"id": 1, "skuId": 2, "quantity": "3",
   "unitPriceVnd": 1000, "active": true},
  {"id": 2, "skuId": 2, "quantity": -1,
   "unitPriceVnd": 1000, "active": true},
  {"id": 3, "skuId": 2, "quantity": 1.5,
   "unitPriceVnd": 1000, "active": true},
  {"id": 4, "skuId": 2, "quantity": 1,
   "unitPriceVnd": 1000}
]
```

Every record must be rejected **if** the contract requires `quantity` to be a positive integer and `active` to be required. This suite tests **input-boundary correctness**, not valid inputs for timing summation loops.

## 8. Step 4 — Define the Workload Before Benchmarking

A **workload** specifies the operations the system actually executes, including shares, frequencies, sizes, concurrency, and observed outputs. Example:

| Workload | Operation | Assumed Share | What to Measure |
| --- | --- | --- | --- |
| **W1 — Scan** | Scan all active lines and compute total | 60% of calls | Scan speed, memory touched, computed total |
| **W2 — Lookup** | Look up by `id` and read entire record | 20% | Lookup latency and index overhead |
| **W3 — Update** | Toggle active flag or quantity of one item | 15% | Write, sync, and structure maintenance cost |
| **W4 — Group** | Sum totals grouped by `skuId` | 5% | Key skew, group memory, hashing overhead |

These shares are **illustrative assumptions**. If production sees 95% lookups and 5% scans, conclusions from the table above do not apply directly.

For each workload, record:

- Input size or items per request.
- Read/write percentages, update frequency, concurrency.
- Key distribution and duplication rate.
- Required end-to-end latency or throughput bounds.
- Scope: includes parsing, validation, layout conversion, and I/O, or compute kernel only?
- Pre- and post-operation invariants.
- How outputs are consumed so optimizers do not eliminate dead work.

### 8.1. Separating Measurement Scopes

Two different questions require two different measurements:

1. **Core kernel measurement:** data is already valid and in the target layout. Compares scan loop costs between AoS and SoA.
2. **End-to-end measurement:** from raw input through parse/validate/convert, processing, and output emission. Compares total application cost of each design.

If SoA requires converting object arrays into numeric arrays before every scan, measuring only the SoA loop hides a major cost. If you convert once and scan 1,000 times, conversion amortizes across many passes. Measure according to the true data lifecycle.

## 9. Step 5 — Designing Alternatives for Fair Comparison

A sound experiment varies **one main hypothesis at a time**, holds other factors equivalent, and verifies that alternatives preserve identical semantics.

Example comparing AoS and SoA for calculation W1.

### 9.1. Option A: Record Array (Logical AoS)

```ts
type Line = Readonly<{
  id: number;
  skuId: number;
  quantity: number;
  unitPriceVnd: number;
  active: boolean;
}>;

function totalActiveAoS(lines: readonly Line[]): number {
  let total = 0;
  for (const line of lines) {
    if (line.active) {
      total += line.quantity * line.unitPriceVnd;
    }
  }
  return total;
}
```

In TypeScript, `Line[]` is an array of references to engine-managed objects. This is **logically** "AoS"—it does not guarantee JavaScript objects sit contiguously like C/C++ `struct[]`.

### 9.2. Option B: Contiguous Numeric Columns (SoA)

```ts
type Columns = Readonly<{
  quantity: Uint16Array;
  priceVnd: Uint32Array;
  active: Uint8Array;
}>;

function toColumns(lines: readonly Line[]): Columns {
  const n = lines.length;
  const quantity = new Uint16Array(n);
  const priceVnd = new Uint32Array(n);
  const active = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const line = lines[i];
    quantity[i] = line.quantity;
    priceVnd[i] = line.unitPriceVnd;
    active[i] = line.active ? 1 : 0;
  }

  return { quantity, priceVnd, active };
}

function totalActiveSoA(columns: Columns): number {
  const { quantity, priceVnd, active } = columns;
  if (quantity.length !== priceVnd.length ||
      quantity.length !== active.length) {
    throw new Error("Columns must have equal length");
  }

  let total = 0;
  for (let i = 0; i < quantity.length; i++) {
    if (active[i]) {
      total += quantity[i] * priceVnd[i];
    }
  }
  return total;
}

const lines = generateLines(100_000, 2_000, 2026, "uniform");
const columns = toColumns(lines);

const a = totalActiveAoS(lines);
const b = totalActiveSoA(columns);
if (a !== b) {
  throw new Error("Representations produced different results");
}
```

This snippet assumes functions and types from earlier blocks are in the same file. **The conversion step** `toColumns` must receive contract-validated data, because typed arrays silently wrap or truncate out-of-range values. Untrusted input must be validated first; TypeScript's `Line` type alone provides no runtime safety.

Under the assumed bounds (`quantity` ≤ 100, `unitPriceVnd` ≤ 200,000, `N` ≤ 1,000,000), the maximum total is:

\[
1.000.000 \times 100 \times 200.000
= 20.000.000.000.000
\]

This is below JavaScript's `Number.MAX_SAFE_INTEGER` (9,007,199,254,740,991), so integer multiplication and summation in the example remain exact for comparison. For larger domains, change numeric representations or check bounds before computing.

### 9.3. Comparing All Relevant Costs

When two options share identical semantics and outputs, compare:

- Data generation and input parsing time (when in scope).
- Representation or index construction time.
- Runtime across W1 and all other workloads.
- Peak memory and allocation counts.
- Cost of updates, insertions, and deletions.
- Cost of converting data back into API/UI shapes.
- Contract complexity, error-checking burden, and maintainability.

Never extrapolate from W1 results to claim SoA is optimal for W2 lookups or W3 updates.

## 10. Step 6 — Defining Evaluation Criteria

A balanced criteria set covers **correctness**, **non-functional traits**, and **design complexity**.

### 10.1. Group A — Mandatory Conditions (*Hard Gates*)

These conditions are never traded away for speed:

| Condition | Verification Method | Standard |
| --- | --- | --- |
| Data contract | Valid/invalid input cases and invariant checks | Accepts only contract-compliant data |
| Semantic equivalence | Run same dataset across alternatives | Identical outputs per published rules |
| Safe numeric domain | Check type limits and extreme values | No silent overflow or truncation |
| Consistency | Test updates, state, and concurrency if applicable | No lifecycle invariant violations |
| Recoverability | Inject read/write, schema, or interruption failures | Deterministic error behavior and recovery |

If an option fails any mandatory gate, it is **ineligible** for performance ranking.

### 10.2. Group B — Performance and Resources

| Metric | Meaning | Recording & Notes |
| --- | --- | --- |
| **Latency** | Time to complete one request/batch | Record ms; separate compute kernel vs. end-to-end |
| **p50, p95, p99** | Response-time percentiles | Gather enough samples for meaningful tails; log sample count and method |
| **Throughput** | Requests/items processed per second | Specify exact units: rows/s, batches/s, requests/s |
| **Peak memory** | Highest memory observed during test | Specify RSS/heap/allocated per tool; never mix units |
| **Allocations / GC** | Object allocations and GC pauses | Can cause latency jitter in managed runtimes |
| **CPU and cache** | CPU usage, cache misses, bandwidth | Requires profiling tools and platform understanding |
| **Conversion cost** | Cost of AoS ↔ SoA conversion or index building | Amortize by actual conversion frequency |
| **Startup / warm-up** | Initialization and JIT compilation cost | Matters for one-off or short-lived jobs |

For throughput:

\[
\text{Throughput} =
\frac{\text{completed items}}{\text{total time in seconds}}
\]

If scanning 100,000 rows takes 10 ms, throughput is 10 million rows/second for **that scan**. Never infer that the service can handle 10 million HTTP requests/second; a request and a row are different units.

### 10.3. Group C — Clarity and Maintenance Cost

A faster design that breeds index bugs, complicates updates, or fractures API contracts may not be worth adopting.

A simple rubric:

| Question | How to Evaluate |
| --- | --- |
| Is the model easy to explain to business stakeholders? | Concepts, units, and invariants have clear names |
| Are operations easy to unit-test independently? | Deterministic inputs, comparable outputs, minimal side effects |
| Does mutable state have clear boundaries? | Clear ownership and mutation timing |
| Is it easy to add fields or variants? | Measure modification cost and compatibility |
| Are errors easy to observe? | Useful logs/metrics, reproducible test cases |
| Does it fit team skills? | Complexity justified by requirements and measured gains |

You may score on a 1–5 scale with written rationale, yet **never replace measurement with gut-feel scores**. Reviewers must agree on what each score means and record reasoning.

## 11. Step 7 — Designing a Reliable Benchmark Process

### 11.1. Before Measuring

1. **Freeze code and datasets:** identical version, seed, profiles, and scales.
2. **Verify outputs:** match small hand-calculated answers and cross-check alternatives on large sets.
3. **Define timing boundaries:** core algorithm vs. full pipeline, including or excluding conversion/setup.
4. **Control the environment:** identical machine, CPU, runtime, optimization flags, background load, and data setup.
5. **Warm up when appropriate:** for JIT runtimes, run untimed warm-up passes before sampling; measure cold starts separately if required.
6. **Pick repetition counts:** enough runs to capture variance; especially when evaluating p95/p99, collect many observations.
7. **Order experiments sensibly:** alternate or interleave option ordering across sessions to reduce CPU thermal throttling and background noise.

### 11.2. During Measurement

- Use a monotonic clock with suitable resolution, such as `performance.now()` where supported.
- Ensure results are consumed/verified; optimizing compilers can eliminate unused computations.
- Do not log per item inside timed sections.
- Do not mix data generation, summation, and file I/O if isolating scan cost.
- Avoid timings too short for clock resolution; batch iterations and divide if needed.
- Record memory growth, GC activity, and anomalous system behavior.
- Separate **sequential** from **parallel** execution; high single-core speed does not guarantee equal scaling when workers contend for resources.

### 11.3. After Measurement

- Re-verify that outputs across options remain equivalent.
- Report sample counts, median, spread (e.g., min–max or interquartile range), and tail percentiles where sample size suffices.
- Report results separately per profile: tiny, typical, peak, skewed, mutation.
- Note failed runs or reruns; do not cherry-pick fastest trials.
- Archive benchmark scripts, seeds, and configs for reproducibility.

**Caution on p99:** 20 runs are insufficient to estimate the 99th percentile of latency reliably. When p99 matters, measure many representative requests across multiple sessions while watching external interference.

### 11.4. Basic Timing Code Pattern

This illustration assumes datasets and functions from Sections 7 and 9 are in scope:

```ts
function elapsedMs(compute: () => number): {
  samples: number[];
  result: number;
} {
  // Warm-up passes can be tuned per runtime.
  for (let i = 0; i < 5; i++) compute();

  const samples: number[] = [];
  let result = 0;

  for (let i = 0; i < 30; i++) {
    const start = performance.now();
    result = compute();
    samples.push(performance.now() - start);
  }

  return { samples, result };
}

const input = generateLines(100_000, 2_000, 2026, "uniform");
const cols = toColumns(input); // Outside pure scan timing
const aos = elapsedMs(() => totalActiveAoS(input));
const soa = elapsedMs(() => totalActiveSoA(cols));

if (aos.result !== soa.result) {
  throw new Error("Non-equivalent results");
}

console.log({
  aosSamplesMs: aos.samples,
  soaSamplesMs: soa.samples,
  totalVnd: aos.result
});
```

This is an **illustrative timing harness**, not a production-grade benchmark suite: 30 runs teach variance observation yet are too few for high percentiles, and running A then B in fixed order can suffer JIT, background-load, and thermal bias. For serious evaluation, gather more samples, alternate order across sessions, inspect cross-run variance, and use environment-appropriate benchmark/profiling tools.

## 12. Interpreting Results Without Confusing Correlation with Causation

Suppose you observe the following **hypothetical figures illustrating how to read results**, not actual executed benchmarks:

| Option | Scan 1M Lines | One-Time Conversion Cost | Peak Memory | Notes |
| --- | ---: | ---: | --- | --- |
| A — object array | 15 ms | 0 ms | Measure in real runtime | Simple per-record manipulation |
| B — typed arrays | 8 ms | 35 ms | Measure in real runtime | May fit repeated column scans |

If converting to SoA **for a single scan**, total hypothetical time is `35 + 8 = 43 ms`, slower than `15 ms`. If converting **once to run 100 scans**, totals become:

- A: `100 × 15 = 1,500 ms`.
- B: `35 + 100 × 8 = 835 ms`.

This arithmetic illustrates **amortizing conversion cost**, omitting factors like GC, state mutations, result persistence, memory footprint, and end-to-end latency. It shows why **data lifecycle** can outweigh the speed of an isolated loop.

### 12.1. Do Not Over-Extrapolate

Seeing SoA run faster in W1 does **not** prove:

- SoA always beats AoS.
- Every service should use typed arrays.
- SIMD was actually executed.
- ECS will improve performance.
- Option B lowers HTTP latency or uses less RAM.

Claiming mechanisms like SIMD or cache locality requires additional evidence: CPU profiles, compiler vectorization reports (when available), hardware performance counters, and target-architecture measurements. In JavaScript, optimization behavior also depends on the engine and JIT state.

### 12.2. Evaluating with Acceptance Thresholds and Priorities

Define thresholds before running tests—for example, **hypothetical project requirements**:

| Criterion | Illustrative Threshold | Meaning |
| --- | --- | --- |
| Correctness | 100% of contract cases and hard invariants pass | Disqualification gate |
| W1 typical | Median under 20 ms/batch | Normal processing capability |
| W1 peak | Batch completes within 100 ms at assumed peak | Stability as element count grows |
| Peak memory | Within target environment RAM budget | Prevents resource failures |
| Conversion time | Included in end-to-end pipeline | Prevents hidden costs |
| Mutability / updates | Zero sync bugs or misaligned indices | Lifecycle correctness |
| Maintenance complexity | Clear owner, tests, and schema extensibility | Long-term viability |

Thresholds matter only when **anchored to real requirements**. If both designs satisfy them, a clearer, easier-to-modify design with lower conversion cost may win even without the lowest scan time. If the simple option misses resource limits, investing in the more complex layout becomes justified.

## 13. Connecting to ECS, Batch Processing, Locality, and SIMD

Representative datasets also matter for optimization techniques in Data-Oriented Design.

### 13.1. ECS: Measure Both Queries and Component Churn

In Entity–Component–System architectures, entities are IDs, components hold data, and systems process entities matching a component set. A benchmark creating one million entities with the exact same two components and scanning linearly only exercises sequential iteration.

To represent real games/simulations, add profiles with:

- Entities carrying diverse component sets.
- Many entities spawned/destroyed each frame.
- Components added/removed causing archetype migrations.
- Systems reading few components vs. writing many components.
- Hot-spot or random update patterns.

Evaluate **entity creation/destruction**, **component add/remove**, **queries**, and **system execution** individually before summing frame times.

### 13.2. Batch Processing: Batch Size Trade-Offs

Increasing batch size cuts orchestration overhead yet causes:

- Longer wait times to fill a batch.
- Larger buffer memory.
- Higher latency for the first element in the batch.
- Harder fault isolation and per-item retries.

Build profiles at batch sizes 1, 100, 1,000, and 10,000 items (examples only), recording both **throughput** and **end-to-end latency**. Simulate both steady arrivals and burst arrivals—never benchmark solely on a batch already sitting in RAM.

### 13.3. SIMD: Numeric Patterns and Branching Govern Vectorization

When evaluating processing multiple values per instruction:

- Use uniform numeric data and contiguous arrays where suitable.
- Compare loops with sparse vs. dense conditions and varying active ratios.
- Test element counts not divisible by vector width.
- Verify output equivalence; watch floating-point drift and rounding differences.
- Confirm the compiler/runtime actually emits vectorized instructions before crediting SIMD for speedups.

Never treat "uses SoA" or "has a `for` loop" as proof of SIMD execution.

### 13.4. Memory and Locality: Small Datasets Mislead

A dataset small enough to fit inside CPU caches can make both options blazingly fast and mask RAM access costs. Datasets exceeding cache expose differences. Yet increasing element counts changes more than one variable: it can simultaneously raise GC pressure, paging costs, and cache-miss rates.

Therefore, test **multiple scale tiers** and record physical byte sizes rather than record counts alone. With JavaScript object arrays, never estimate object sizes as if they were C structs—engine internals govern layout.

## 14. Analysis Workflow from Requirements to Decision

```mermaid
flowchart TD
    A["Identify business requirements"] --> B["Publish contract and invariants"]
    B --> C["Describe workload and lifecycle"]
    C --> D["Build sample dataset matrix"]
    D --> E["Generate data and verify representativeness"]
    E --> F["Build candidate designs"]
    F --> G["Verify output equivalence"]
    G --> H{"Passes hard gates?"}
    H -->|No| I["Fix design or test data"]
    I --> G
    H -->|Yes| J["Benchmark across profiles and workloads"]
    J --> K["Synthesize performance, memory, maintenance cost"]
    K --> L["Decide against thresholds and real needs"]
```

Recommended process:

1. **Frame the evaluation question:** "Does SoA cut W1 scan time on peak data?" rather than "Is SoA good?".
2. **Write the data contract:** types, units, valid bounds, required fields, invariants.
3. **Map the workload:** frequencies of scans, lookups, updates, and side effects.
4. **Create the profile matrix:** typical, peak, skewed, boundary, mutation.
5. **Generate/collect reproducible data:** seeds and parameters; verify target statistical traits.
6. **Establish a simple baseline:** preserves outputs and gives repeatable measurements.
7. **Experiment under identical conditions:** examine both core kernels and end-to-end flows.
8. **Make a conditional decision:** select only options satisfying contracts, resource thresholds, and maintenance costs.

You do not need to test every conceivable optimization. Keep experiment scope focused on answering the stated question.

## 15. Evaluation Sheet Template for Projects

```text
Experiment name:
  Scan total amount of active order lines

Question:
  For workload W1, does SoA reduce scan time after accounting for
  data conversion costs in the real lifecycle?

Contract:
  unique id; valid skuId; quantity 1..100;
  unitPriceVnd 0..200000; active is boolean;
  total is a safe integer

Dataset:
  Seed: 2026
  Generator version: v1
  Typical: 100,000 lines; 2,000 SKUs; uniform
  Peak: 1,000,000 lines; 20,000 SKUs; uniform
  Skewed: 1,000,000 lines; 80% picks from top 1% hot SKUs
  Boundary: zero price, all inactive, single line,
            upper-bound values

Workload:
  W1: scan total amount
  W2: lookup by id
  W3: update active/quantity
  W4: group by skuId

Measurement scope:
  Core scan isolated; end-to-end including conversion;
  state explicitly whether conversion happens once or per request

Hard gates:
  Exact results, zero data loss, invariants preserved

Metrics:
  Median ms, p95 ms (if sample count suffices), rows/s,
  peak memory, allocations, conversion ms,
  update time, and maintenance cost

Environment:
  Hardware / OS / runtime / code version / config flags

Conclusion:
  State clearly which option, profiles, and workloads the finding covers;
  record measurements, test limits, and next verification steps
```

Archive this sheet alongside benchmark code and generator settings so teammates can reproduce or challenge findings.

## 16. Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Using only a few "clean" records | Misses boundary bugs and large-scale bottlenecks | Use a tiny–typical–peak–skewed–boundary profile matrix |
| Generating random data without a seed | Cannot reproduce exact inputs when results diverge | Record seed, parameters, and generator version |
| Assuming uniform distributions | Misses hot keys and update contention | Measure or simulate skewed distributions |
| Timing loops while omitting conversion cost | Locally optimal option can be slower end-to-end | Measure both core kernel and end-to-end |
| Comparing two algorithms with different semantics | Apparent speedup comes from skipping work | Verify outputs and invariants before benchmarking |
| Running once and reporting fastest time | Conclusions reflect machine/JIT noise | Repeat across sessions, report stats and conditions |
| Claiming SIMD from faster timings | Attributes cause without evidence | Inspect machine code/profiler and vectorization conditions |
| Measuring throughput while ignoring latency | Large batches can leave users waiting too long | Measure both throughput and latency percentiles |
| Benchmarking reads only | Hides insertion, deletion, and update costs | Simulate full data lifecycle |
| Using datasets with personal info unnecessarily | Increases privacy risk and hinders experiment sharing | Use synthetic data or suitable statistical summaries |
| Making "fastest" the sole criterion | Produces fragile, buggy, resource-hungry designs | Treat correctness as a hard gate; use multi-criteria evaluation |

## 17. Practice Exercises

### Exercise 1 — Building a Profile Matrix

A system ingests location events from 10,000 devices, averaging one event every 5 seconds. Propose at least four representative data profiles to evaluate ingestion and storage. Explain which profile tests burst arrivals and which tests duplicates.

### Exercise 2 — Calculating Data and Throughput

Suppose 250,000 line items are processed in 25 ms. What is scan throughput in rows/second? Does this result prove the service can handle that many HTTP requests/second?

### Exercise 3 — Verifying Two Representations

You convert one million records from AoS to SoA. List at least five invariants that must hold before declaring the two representations equivalent.

### Exercise 4 — Choosing a Fair Benchmark

Design A reads a record list and sums totals in 20 ms. Design B converts to SoA in 40 ms, then sums totals in 8 ms. If each batch is summed only once, which design has lower combined processing time? What if the same batch is scanned 20 times? Which costs are still missing from this comparison?

### Exercise 5 — Multi-Criteria Decision

An ECS design speeds up a particle-update loop by 25%, yet adding/removing components becomes much slower and debugging complexity rises sharply. Describe what information must be gathered before adopting ECS in production.

<details>
<summary>Answer Hints</summary>

**Exercise 1.** Possible profiles: steady rate at 2,000 events/second (10,000 / 5), peak load when many devices report simultaneously, reconnect-backfill bursts after outages, and profiles with duplicate/late events. Measure latency, throughput, queue depth, correctness, and deduplication policy.

**Exercise 2.** `250,000 / 0.025 = 10,000,000` rows/second. This is throughput of the measured scan, not HTTP requests/second—each request also carries I/O, networking, validation, orchestration, and other costs.

**Exercise 3.** Equal element counts; equal lengths across all columns; order and field mapping to the exact same record; preserved units and numeric domains; no silent truncation/overflow; preserved unique IDs; preserved `active` semantics; identical computed outputs.

**Exercise 4.** One pass: A = 20 ms, B = 40 + 8 = 48 ms, so A has lower combined time. Twenty passes: A = 400 ms, B = 40 + 20 × 8 = 200 ms, so B is lower in the simple model. Missing costs include memory, reverse conversion, mutations, GC, and real-world timing variance.

**Exercise 5.** You need update-loop frequency, entity counts, component churn rate, archetype query cost, component additions/removals per frame, memory footprint, debuggability, correctness, and latency targets. Measure the composite workload at realistic ratios against acceptance thresholds.

</details>

## 18. Summary and Glossary

- **Representative dataset:** data preserving characteristics that affect the evaluation question.
- **Workload:** how the system reads, writes, and processes data along with frequencies and execution conditions.
- **Data profile:** a parameter set describing scale, distribution, lifecycle, or access patterns.
- **Distribution / skew:** how values and keys appear; traffic may concentrate on a few hot keys.
- **Boundary case:** inputs near limits or special cases that must be handled accurately.
- **Invariant:** a condition that must hold at a defined stage.
- **Seed:** initialization parameter for a pseudorandom generator enabling reproducible datasets.
- **Baseline:** reference implementation for verifying correctness and comparing alternatives.
- **Benchmark:** controlled performance measurement with defined data, workload, environment, and metrics.
- **Latency:** time to complete an operation or request.
- **Throughput:** requests or items completed per unit of time.
- **Peak memory:** highest memory observed within the measurement scope.
- **AoS / SoA:** Array of Structures / Structure of Arrays—two layouts serving different access patterns.
- **ECS / batch / SIMD:** respectively Entity–Component–System organization, batch processing, and single-instruction multiple-data execution.

Designing representative sample datasets and evaluation criteria bridges **business contracts** and **technical design decisions**. Start from data characteristics, access patterns, and lifecycles; verify correctness first; then measure performance under reproducible conditions. This approach lets you balance readable code, clear state management, and evidence-based performance optimization.
