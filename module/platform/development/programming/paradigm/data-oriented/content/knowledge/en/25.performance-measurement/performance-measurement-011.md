# Keeping Correctness and Maintainability in Selection Criteria

> **Chapter:** Performance Measurement  
> **Module:** DATA_ORIENTED_PROGRAMMING — data-oriented programming mindset: explicitly representing data contracts, minimizing unnecessary mutable state, separating processing from data models; while weighing memory layout, locality, ECS, batching, and SIMD. This lesson explains how to make performance optimization decisions **without sacrificing correctness or creating disproportionate maintenance costs**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why a variant that runs faster in a microbenchmark can still be the worse choice for production.
2. Write **correctness contracts** and pick invariants that must never break before optimizing.
3. Distinguish **mandatory constraints (hard constraints)** from **negotiable dimensions (trade-offs)**.
4. Measure throughput, p50/p95/p99 latency, allocations, GC, peak memory, and end-to-end costs on the same workload.
5. Avoid comparing two implementations that differ in data, precision, validation, errors, ordering, or side effects.
6. Use reference implementations, unit/property/metamorphic tests, and differential testing as correctness gates.
7. Quantify speedup, the optimized share via Amdahl's law, measurement noise, and data sensitivity.
8. Recognize maintenance costs caused by code complexity, coupling, versioning, ownership, testing, debugging, and operations.
9. Design decision matrices with hard gates, transparent weights, and evidence confidence levels.
10. Plan trials, rollouts, monitoring, fallbacks, and optimization retirement criteria.
11. Apply evaluation criteria to AoS/SoA, typed arrays, ECS, batching, SIMD, buffer pooling, caches, and serialization.
12. Document decisions in concise records that other teams can reproduce and maintain.

## 2. Optimization is constrained decision-making

Suppose a team has three implementations processing one million events:

- **A:** Readable `map`/`filter`/`reduce` code meeting every requirement.
- **B:** A manual single loop with fewer intermediate allocations.
- **C:** Migrated to SoA/typed arrays, using SIMD or specialized batching.

If measurements only show “C is fastest”, the conclusion misses critical questions:

- Does C return the exact same result set?
- Does C round currency amounts or drop trailing array elements?
- Was the time to convert DTOs into SoA included?
- Did peak memory, p99 latency, retry errors, or data errors rise?
- Can the team safely debug, evolve schemas for, and deploy C over the next two years?
- Does the gain hold on realistic workloads or only on tiny cache-resident inputs?

**The right choice satisfies contracts and operational constraints, then delivers demonstrable gains exceeding the added cost and risk.**

### 2.1. There is no single “performance score”

| Evaluation axis | Quantity | Example |
| --- | --- | --- |
| Correctness | Counts, IDs, values, ordering, errors, concurrency semantics | Cannot miscount a single event |
| Latency | p50, p95, p99, worst-case under workload | p99 must stay below SLO threshold |
| Throughput | Events/s, requests/s within resource bounds | 50,000 events/s |
| CPU | CPU time/event, CPU utilization at steady load | 20% CPU reduction |
| Memory | Peak RSS, heap, external buffers, retained set | Must stay within limits |
| Allocation/GC | Allocated bytes/event, GC time | Reduce hot-path pressure |
| Bandwidth/I/O | Wire bytes, disk writes, DB operations | Reduce transfer cost |
| Maintainability | Complexity, tests, debugging, integration, ownership | Adds 3 adapter layers |
| Risk | Races, aliasing, precision loss, rollout/rollback | Stale view in async code |
| Operating cost | Telemetry, incident response, migrations | Increases supported code paths |

Never sum all columns into one score without defining hard thresholds and units. Some criteria are **disqualifiers**: wrong results or breaching memory quotas cannot be rescued by high throughput.

### 2.2. Engineering gains vs. product goals

For example, cutting CPU by 10% is valuable when:

- CPU is actually the bottleneck;
- it helps meet throughput targets or cuts compute resources;
- it does not worsen tail latency or memory;
- it does not burden operations with unreasonable risk.

If the bottleneck is a database query and the CPU kernel takes only 2% of request time, making the kernel 10% faster barely changes what users feel.

## 3. Define correctness before defining “fast”

A performance comparison is meaningful only when both candidates perform **the exact same observable task**.

### 3.1. What belongs in the contract

- **Values:** fields computed accurately, matching units and precision.
- **Cardinality:** exact counts across map/filter/group/split/join.
- **Identity:** outputs trace back to exact input IDs without dropping or duplicating events.
- **Ordering:** preserved if required by the API; reorderable if explicitly unordered.
- **Missing/null/unknown:** handled strictly per schema.
- **Errors:** validation failures, overflow, unsupported versions, and partial failures behave equivalently.
- **Side effects:** database writes, event emissions, business metrics, and retries never duplicate.
- **Concurrency:** results respect committed snapshots, transactions, and idempotency.
- **Security:** never skip authentication or input checks for speed.
- **Resources:** never retain buffers past lifecycles or breach quotas.

### 3.2. “Faster” by skipping work is an invalid comparison

Baseline example:

```ts
function processRecords(
  raw: readonly unknown[]
): readonly ValidRecord[] {
  return raw.map(decodeAndValidate);
}
```

Optimization candidate:

```ts
function processRecordsFast(
  raw: readonly unknown[]
): readonly ValidRecord[] {
  return raw as ValidRecord[];
}
```

The “fast” candidate drops boundary validation, risking data corruption or downstream crashes. Regardless of speed numbers, this is **not** a semantics-preserving optimization.

Likewise, comparing a kernel on pre-packed typed arrays against a baseline that must parse JSON and allocate arrays compares two different scopes. Measure kernel-only to study causes, then report end-to-end too.

### 3.3. Conservation across transformations

| Transformation | Count | IDs | Values |
| --- | --- | --- | --- |
| Map 1–1 | Preserves count | 1–1 mapping | Per transformation contract |
| Sort | Preserves count | Preserves ID multiset | Per-ID values unchanged |
| Filter | Accepted + rejected = input | Every source classified | Sum over valid items only, or reconcile both groups |
| Dedup | Physical count may shrink | Contract unique keys | Replays never double-count |
| Group | Group count may shrink | Provenance from sources | Per-group and global sums exact |
| Split | Row count may grow | Preserves parent/child map | Child parts sum to parent |
| Join 1–n | Row count may grow | Explicit multiplicity | Avoid unintended sum multiplication |
| AoS↔SoA | Preserves active count | ID moves with all columns | Preserves numeric representation |
| ECS spawn/destroy | Count changes intentionally | Valid handle generations | Components belong to exact entity |
| Serialize↔decode | Per schema | IDs unchanged | Round-tripped values stay in domain |

Never apply “output length equals input length” blindly to every pipeline. Tests must specify what is conserved.

## 4. Separate correctness gates from weighted trade-offs

Let:

\[
C(v) =
\begin{cases}
1 & \text{if version }v\text{ satisfies all mandatory contracts}\\
0 & \text{if any violation occurs}
\end{cases}
\]

Compare benefits only among candidates satisfying `C(v)=1`.

A sound selection flow:

```mermaid
flowchart TD
  A["Optimization candidate"] --> B{"Preserves semantics and invariants?"}
  B -->|No| R["Reject or fix"]
  B -->|Yes| C{"Meets SLO / memory / security budget?"}
  C -->|No| R
  C -->|Yes| D["Benchmark on same workload, enough samples"]
  D --> E["Assess maintenance effort and risk"]
  E --> F{"Meaningful, reproducible benefit?"}
  F -->|No| G["Prefer maintainable baseline"]
  F -->|Yes| H["Canary / rollout / monitoring / fallback"]
```

### 4.1. Why not use weighted scores to offset correctness bugs?

A hypothetical rubric giving “correctness” 30% and “throughput” 70% could score a variant that drops 0.1% of events highly if it runs twice as fast. That makes no sense when data loss is forbidden.

Apply **hard constraints** first: wrong results, contract violations, or data leaks disqualify immediately rather than deducting points. Only among qualifying candidates do you trade off time, memory, CPU, complexity, and cost.

### 4.2. Correctness gates can have defined tolerances

In physics simulations, replacing scalar loops with SIMD can shift results slightly due to operation ordering. When permitted by contract, the gate uses mathematically grounded tolerances across representative test data.

For money, IDs, counts, status codes, or dropped/duplicated events, checks must normally be **exact**. Never add an epsilon to hide identity bugs or off-by-one-cent currency errors.

## 5. What is maintenance cost and how is it measured?

Maintenance cost is not just line count. It is the total ongoing effort and risk to keep evolving, debugging, and operating a solution across the product's lifetime.

### 5.1. Components

| Component | Question | Observable signals |
| --- | --- | --- |
| **Comprehension complexity** | Can new engineers grasp the invariants accurately? | Review/onboarding time, branch complexity |
| **Schema-change complexity** | How many places must change to add one field? | Adapter, serializer, and fixture counts |
| **Testing cost** | Were new concurrency/ownership states added? | Test matrix size and regression runtime |
| **Debuggability** | When p99 spikes or data breaks, can root cause be traced? | Traces, logs, deterministic repro |
| **Coupling / lock-in** | Is it tied to a specific runtime/hardware/compiler? | Build variants, platform compatibility |
| **Release cost** | Does it need custom feature flags/canaries/rollbacks? | Runbooks, gates, deployment steps |
| **People risk** | Does only one author understand the custom optimizer? | Bus factor, design documentation |
| **Incident cost** | How hard is recovery if one byte/ID goes wrong? | Blast radius, MTTR, data repair |
| **Technical debt** | Are there undated “fix later” TODOs? | Legacy code paths, retirement criteria |
| **Operational observability** | Does it need extra metrics/profiling? | Instrumentation and overhead |

### 5.2. Do not absolutize a single metric

Fewer lines of code are not always easier to maintain: a dense SIMD intrinsics loop can be shorter yet harder to read than a declarative pipeline. Cyclomatic complexity flags intricate branching yet misses ownership lifetimes or schema-evolution friction.

Conversely, slightly longer code with explicit validation and documented invariants can be **far easier to maintain**.

### 5.3. Turn vague risks into concrete work items

Instead of writing “SoA is complex”, enumerate specifics:

- Requires maintaining `entityId ↔ denseIndex` mappings.
- Delete/swap-remove must shift six columns in lockstep.
- Every parser/serializer must respect the same `activeCount`.
- Snapshots need synchronization barriers while world state mutates.
- Each field needs alignment and precision checks.
- Needs handle-generation tests and tail-lane tests.

Specifics enable realistic estimation, targeted code reviews, and concrete guardrails.

## 6. Seven minimum questions before optimizing code

1. **What is the real workload?** Row counts, fields, sizes, concurrency, ID distributions, and error rates?
2. **Where is the bottleneck?** CPU compute, parsing, allocations, GC, copying, I/O, locks, or queues?
3. **Which contract invariants apply?** Counts, IDs, values, ordering, errors, side effects.
4. **Was the baseline measured reliably?** Versions, hardware, warm-up, samples, p95/peak?
5. **Which representations change?** Are there packing, copying, growth, or retention costs?
6. **Who will operate and modify it?** Schema evolution, test matrix, ownership, fallback?
7. **What evidence suffices to keep it?** Gain threshold, uncertainty, regression gates, rollback?

You do not need perfect answers before every quick prototype. Before shipping changes to production, however, every question needs an answer or explicitly accepted risk.

## 7. Running scenario: aggregating order payment events

Suppose a system ingests payment events. Each event has a stable `eventId`, an `orderId`, and `amountMinor` (an integer in minor currency units, single currency in this example).

Requirements:

- Deduplicate duplicate deliveries by `eventId`.
- Never merge distinct events merely because they share an `orderId`.
- Sum money amounts exactly.
- Allow arbitrary source ordering if the response contract is an order map.
- Record each unique consistent event once.
- Detect and reject same `eventId` with conflicting payload.
- Never skip validation for speed.
- Decode untrusted raw data strictly per contract.
- Results remain durable across retries.

### 7.1. Domain types

```ts
type Event = Readonly<{
  eventId: string;
  orderId: string;
  amountMinor: bigint;
}>;

type Totals = ReadonlyMap<string, bigint>;

type AggregateResult = Readonly<{
  acceptedCount: number;
  replayCount: number;
  totalsByOrder: Totals;
}>;
```

This example uses `bigint` for money to prevent `number` sums from overflowing safe integers. `bigint` does not serialize directly to JSON by default; boundary encoders need decimal strings or validated binary integers.

### 7.2. Preconditions for the aggregation function

The function below receives **already validated and decoded `Event` objects**. It does not replace boundary parsers or idempotent database transactions. Two events sharing an `eventId` with differing payloads indicate a conflict and must throw—never silently keep the first payload.

### 7.3. Readable reference implementation

```ts
function sameEvent(a: Event, b: Event): boolean {
  return a.eventId === b.eventId &&
    a.orderId === b.orderId &&
    a.amountMinor === b.amountMinor;
}

function aggregateReference(
  events: readonly Event[]
): AggregateResult {
  const seen = new Map<string, Event>();
  const totals = new Map<string, bigint>();
  let replayCount = 0;

  for (const event of events) {
    if (
      event.eventId.length === 0 ||
      event.orderId.length === 0 ||
      event.amountMinor < 0n
    ) {
      throw new Error("Invalid domain Event");
    }

    const prior = seen.get(event.eventId);

    if (prior !== undefined) {
      if (!sameEvent(prior, event)) {
        throw new Error(
          "Conflicting payload for ID " + event.eventId
        );
      }
      replayCount++;
      continue;
    }

    seen.set(event.eventId, event);
    totals.set(
      event.orderId,
      (totals.get(event.orderId) ?? 0n) +
        event.amountMinor
    );
  }

  return {
    acceptedCount: seen.size,
    replayCount,
    totalsByOrder: totals
  };
}
```

Observable invariants:

- `acceptedCount + replayCount === events.length` when no conflict occurs.
- `sum(totals) === sum(unique accepted amounts)`.
- Each `orderId` retains exact association with its events.
- Duplicate `eventId` with conflicting payload must error.
- Map iteration order is outside the response contract unless specified; when serializing, keys can be sorted deterministically.

### 7.4. What the reference does not yet handle

It does not enforce batch size limits, input byte caps, currency IDs, or durable transactions. Production needs boundary decoders, request quotas, and storage idempotency. When comparing optimization candidates, **never drop those layers from only one side**.

## 8. An optimization candidate can alter semantics

A version using `Number` and typed arrays:

```ts
// Intentionally WRONG example for large monetary totals:
function fastButIncorrect(
  amounts: Float32Array
): number {
  let total = 0;

  for (let i = 0; i < amounts.length; i++) {
    total += amounts[i];
  }

  return total;
}
```

`Float32Array` shrinks numeric storage compared to other layouts yet rounds amounts. It also drops `eventId`s, `orderId`s, and deduplication logic. **It cannot be claimed equivalent** to `aggregateReference` based on high throughput.

### 8.1. When would such an optimization be valid?

If data were inherently Float32 sensor measurements, the domain allowed approximation, and only an approximate sum were needed, that kernel could fit. Yet that is a **different contract** from exact integer currency totals.

To optimize the payment problem validly:

- Keep `bigint` totals with intact event IDs.
- Optimize parsers or reduce intermediate allocations without altering numeric domains.
- Partition accepted events by order, processing batches idempotently.
- Use integer typed arrays only if individual record bounds are proven and accumulators cannot overflow, accounting for conversion, endianness, and BigInt costs.
- Optimize queries/DB paths if profiles show I/O, not arithmetic, is the bottleneck.

### 8.2. Identical total yet wrong identity

```text
Input:  (E1, O1, 100), (E2, O2, 100)
Output: (E1, O1, 100), (E1, O1, 100)
```

Count and total both match, yet event E2 disappeared. Dedup or SoA optimizations must preserve identity mappings; checking only aggregate sums misses this bug.


## 9. Build the correctness gate before benchmarking

A correctness gate must catch candidates producing wrong answers even when running fast.

### 9.1. Verify keyed aggregation results

```ts
function assertSameTotals(
  expected: Totals,
  actual: Totals
): void {
  if (expected.size !== actual.size) {
    throw new Error("Different order group count");
  }

  for (const [orderId, amount] of expected) {
    if (!actual.has(orderId)) {
      throw new Error("Missing orderId " + orderId);
    }

    if (actual.get(orderId) !== amount) {
      throw new Error("Wrong amount for " + orderId);
    }
  }
}

function assertSameAggregate(
  expected: AggregateResult,
  actual: AggregateResult
): void {
  if (
    expected.acceptedCount !== actual.acceptedCount ||
    expected.replayCount !== actual.replayCount
  ) {
    throw new Error("Count conservation failed");
  }

  assertSameTotals(
    expected.totalsByOrder,
    actual.totalsByOrder
  );
}
```

If the business contract also requires preserving every accepted `eventId`, `AggregateResult` alone cannot verify provenance. Add accepted-ID receipts or audit fixtures separately, without forcing production to retain all IDs unnecessarily just for tests.

### 9.2. Hand-calculated test cases

```ts
const fixture: Event[] = [
  { eventId: "E-1", orderId: "O-1", amountMinor: 120n },
  { eventId: "E-2", orderId: "O-2", amountMinor: 50n },
  { eventId: "E-1", orderId: "O-1", amountMinor: 120n },
  { eventId: "E-3", orderId: "O-2", amountMinor: 30n }
];

const expected = aggregateReference(fixture);

if (
  expected.acceptedCount !== 3 ||
  expected.replayCount !== 1 ||
  expected.totalsByOrder.get("O-1") !== 120n ||
  expected.totalsByOrder.get("O-2") !== 80n
) {
  throw new Error("Reference fixture mismatch");
}
```

Even the oracle needs hand-verified tests. If baseline and candidate both invoke the same buggy helper, differential tests match while both are wrong.

### 9.3. Test errors that must be rejected

```ts
const conflicting: Event[] = [
  { eventId: "E-1", orderId: "O-1", amountMinor: 5n },
  { eventId: "E-1", orderId: "O-1", amountMinor: 6n }
];

let rejected = false;

try {
  aggregateReference(conflicting);
} catch {
  rejected = true;
}

if (!rejected) {
  throw new Error("Conflict must be rejected");
}
```

Optimized candidates must enforce equivalent error behavior: wording may differ, yet it must never silently sum `11n` or keep the last payload if the contract requires rejection.

### 9.4. Test diverse data shapes

- Empty/singleton inputs, counts just below and above chunk width.
- All unique IDs; heavy replay of the same ID.
- Many events targeting one order.
- Zero-amount events; huge amounts; totals exceeding `Number.MAX_SAFE_INTEGER`.
- Unicode / max-length schema IDs; unknown/missing fields at the decoder.
- Conflicting payloads sharing an ID; flipped order of conflicting events.
- Permuted input orders; varying partition batch sizes.
- Retried messages already committed in storage; concurrent workers.
- Old and new schema/versions requiring support.
- Allocation failures or timeouts if covered by contract.

### 9.5. Properties hold only on their valid input domain

For example, “permuting input leaves accepted events unchanged” fails under a first-wins policy on **conflicting payloads sharing an ID**. For conflict-free inputs, test permutation invariance of unique totals. For conflicting inputs, verify rejection and zero commits regardless of ordering.

## 10. Preserving correctness when moving from AoS to SoA

**AoS:** each entity is a separate object.

```ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: Particle[] = [
  { id: 10, x: 1, y: 2, vx: 0.5, vy: -1 },
  { id: 20, x: 3, y: 4, vx: -2, vy: 0.25 }
];
```

**SoA:** fields live in parallel columns, cutting per-entity objects and potentially aiding locality:

```ts
type ParticleColumns = Readonly<{
  id: Uint32Array;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  count: number;
}>;
```

SoA suits position-update loops yet adds new responsibilities:

- Every column must share a compatible active length.
- `id[i]` must align with `x/y/vx/vy` at that exact index `i`.
- Swap-removing an entity must move all columns together and update the ID→index map.
- Growing buffers can invalidate previously held views.
- `Float32Array` rounds `number` values; enforce numeric tolerances explicitly.
- Serializers and API adapters must honor formats/endianness when needed.
- Mutating worlds may require snapshot/barriers for read consistency.

### 10.1. Choose SoA only when benefits justify the cost

SoA is usually worth evaluating when:

- Hot loops touch only a few columns across many entities.
- Data types are mostly homogeneous.
- The layout persists across many systems, minimizing pack/unpack passes.
- Benchmarks confirm cache locality or memory footprint is a real bottleneck.
- Thorough tests cover sparse/dense mappings and lifecycles.

SoA rarely pays off if every request receives AoS JSON, packs into SoA for one tiny calculation, and unpacks back to AoS. Conversion costs can outweigh loop speedups.

### 10.2. Experiments must measure conversion too

```text
Baseline:
  parse JSON → validate → AoS compute → serialize

Candidate:
  parse JSON → validate → pack SoA → SoA compute
  → unpack DTO → serialize
```

Kernel-only answers *is the SoA kernel faster?*; only full-path measurements answer whether user latency, CPU, and memory actually improve.

### 10.3. Correctness of precision changes

`Float32Array` can fit simulations with tolerance budgets, never `bigint` exact monetary totals. Changing precision is a domain decision, not merely a layout choice.

## 11. Choose representative workloads, never optimize for flattering data

Useful measurements mirror conditions under which the optimization will run.

### 11.1. Workload dimensions to test

| Dimension | Question | Example fixtures |
| --- | --- | --- |
| Size | How many records/batch? | 0, 1, 128, 4,096, 100,000 |
| Field distribution | Short/long, null, optional, Unicode? | Short IDs, long IDs |
| Cardinality | How many unique keys? | 10 / 1,000 / 100,000 order IDs |
| Duplication | What replay/conflict rate? | 0%, 1%, 20% |
| Ordering | Sorted/random/clustered? | Grouped by order or shuffled |
| Cache locality | Does working set fit L1/L2/L3? | Multi-size datasets |
| Concurrency | How many requests/jobs? | 1, 8, 64 |
| I/O | Local buffers or network/storage? | In-memory and end-to-end |
| Run duration | Milliseconds or hours? | Burst, steady state, soak |
| Faults | Retries, invalid items, slow sinks? | Fault injection |
| Remainders | Divisible by SIMD lanes / chunk size? | N=15,16,17; 127,128,129 |
| Retention | How long do queues/caches live? | TTL, warm cache, cold cache |

### 11.2. Do not test only tiny datasets

If 100 elements sit warm in cache, results differ drastically from production processing 1 million elements, allocating buffers, and triggering GC.

Conversely, never benchmark only huge arrays if 99% of real requests hold 20–200 records. Sample across realistic sizes weighted by volume/importance when deciding.

### 11.3. Never use blind uniform random data

Uniform random numbers miss hot keys, skewed distributions, sparse components, fan-out joins, and real access patterns. Use seeded synthetic data **calibrated to real distributions** or properly anonymized datasets.

Never put personally identifiable information (PII) or secrets into benchmark reports.

### 11.4. Cold-start and steady-state differ

JIT compilation, cache warming, pool setup, and DB connections create distinct regimes:

- **Cold-start:** affects startup, serverless, CLIs, short-lived workers.
- **Steady-state:** affects long-lived services and hot loops.
- **Burst:** tests peak memory, queues, and GC spikes.
- **Soak:** exposes growing retention, leaks, and retry backlogs.

A variant fast when warm yet slow on cold start may fail for frequently restarted workloads.

## 12. Separate measurement layers to see how far optimizations reach

```mermaid
flowchart LR
  A["Input bytes"] --> B["Parse/validate"]
  B --> C["Normalize/pack"]
  C --> D["Compute kernel"]
  D --> E["Aggregate/unpack"]
  E --> F["Serialize"]
  F --> G["Queue/I-O"]
```

### 12.1. Kernel-only

Measures the computation loop alone to diagnose CPU hotspots and compare algorithms/layouts. Ensure equivalent prebuilt inputs for both candidates and note preparation is excluded.

### 12.2. Boundary-inclusive

Measures from decoded/validated domain inputs to complete domain outputs, including pack/unpack and temporary allocations. Best for picking internal representations.

### 12.3. End-to-end

Measures from incoming bytes/requests to user-meaningful completion—decoding, validation, compute, serialization, enqueueing, or commits per contract.

If an API responds after DB commit, end-to-end includes commit. If an async API ACKs upon enqueue, report enqueue separately and measure full job completion at pipeline level.

### 12.4. Specify completion criteria

`await write(bytes)` does not always mean bytes reached disk or consumers finished; it may mean merely enqueued. Document whether timings end at “write scheduled”, “socket callback completed”, “DB commit completed”, or “downstream ACK received”.

## 13. Minimal TypeScript benchmark harness

The snippet below illustrates timing a synchronous function once correctness gates pass. The goal is a **reproducible process**, not claiming `performance.now()` suffices for every workload.

### 13.1. Sample summary statistics

```ts
type SampleSummary = Readonly<{
  minMs: number;
  medianMs: number;
  p95Ms: number;
  p99Ms: number;
  maxMs: number;
  sampleCount: number;
}>;

function quantileNearestRank(
  sorted: readonly number[],
  fraction: number
): number {
  if (
    sorted.length === 0 ||
    !Number.isFinite(fraction) ||
    fraction < 0 ||
    fraction > 1
  ) {
    throw new RangeError("Invalid quantile");
  }

  const index = Math.max(
    0,
    Math.ceil(sorted.length * fraction) - 1
  );

  return sorted[index];
}

function summarize(samples: readonly number[]): SampleSummary {
  if (
    samples.length === 0 ||
    samples.some((s) => !Number.isFinite(s) || s < 0)
  ) {
    throw new RangeError("Invalid sample set");
  }

  const sorted = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);

  const medianMs = sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;

  return {
    minMs: sorted[0],
    medianMs,
    p95Ms: quantileNearestRank(sorted, 0.95),
    p99Ms: quantileNearestRank(sorted, 0.99),
    maxMs: sorted[sorted.length - 1],
    sampleCount: sorted.length
  };
}
```

`p95/p99` use nearest-rank here; other libraries interpolate differently. State definitions when comparing across systems. P99 from 10–20 samples is noisy; gather enough samples and production telemetry for tail evaluations.

### 13.2. Multi-round benchmark

```ts
type BenchmarkCase = Readonly<{
  name: string;
  run: () => number;
}>;

function benchmarkSync(
  candidate: BenchmarkCase,
  warmupRounds: number,
  sampleCount: number,
  iterationsPerSample: number
) {
  for (const value of [
    warmupRounds, sampleCount, iterationsPerSample
  ]) {
    if (!Number.isSafeInteger(value) || value < 0) {
      throw new RangeError("Invalid benchmark settings");
    }
  }

  if (sampleCount === 0 || iterationsPerSample === 0) {
    throw new RangeError("Need positive sample sizes");
  }

  let observed = 0;

  for (let i = 0; i < warmupRounds; i++) {
    observed += candidate.run();
  }

  const samples: number[] = [];

  for (let s = 0; s < sampleCount; s++) {
    const start = performance.now();

    for (let i = 0; i < iterationsPerSample; i++) {
      observed += candidate.run();
    }

    const elapsed = performance.now() - start;

    samples.push(elapsed / iterationsPerSample);
  }

  return {
    name: candidate.name,
    ...summarize(samples),
    observed
  };
}
```

This is a pedagogical harness for synchronous functions. It does not isolate GC, thermal throttling, OS scheduling, JIT optimizations, async I/O, or contention. `observed` consumes an output quantity without guaranteeing the compiler won't optimize further.

### 13.3. Async benchmarks

For networking and databases:

- Measure from request start to a meaningful completion milestone.
- Record concurrency and arrival rate.
- Avoid unbounded `Promise.all` over hundreds of thousands of tasks.
- Separate service time from queue wait time.
- Measure per-request p95/p99 and throughput during steady state.
- Ensure identical retries, timeouts, and validation across candidates.

Never substitute this synchronous harness for a real end-to-end load test.

### 13.4. Inputs and outputs must be observed

Timing functions whose outputs go unused fails to reflect real workloads. When using `checksum`, ensure it neither alters semantics nor imposes asymmetric costs across candidates. For complex outputs, keep correctness tests out of timing and consume outputs appropriately.

## 14. Reading measurements: variability, statistics, and reproducibility

Two runs of the same code can differ due to:

- JIT tiering, hidden classes, or runtime heuristics.
- Garbage collection.
- OS scheduler, CPU frequency, thermal throttling.
- Heap state, allocators, page faults.
- Cache warmth and branch prediction.
- Network/DB latency or contention from noisy neighbors.
- Dataset seed/distribution, payload sizes, or concurrency.

### 14.1. Sampling procedure

1. Record hardware/OS/runtime versions, commit, and build flags.
2. Pin dataset or seed and input size.
3. Verify correctness of every variant.
4. Warm up reasonably using representative data.
5. Run multiple samples, alternating baseline/candidate order.
6. Avoid logging or running competing benchmarks during timing.
7. Report min/median/p95/p99 or intervals with sufficient samples; never report only “best run”.
8. Repeat across meaningful batch sizes and concurrency levels.
9. Measure end-to-end and peak memory alongside compute.
10. When results are unstable, report uncertainty instead of picking flattering figures.

### 14.2. Gains smaller than noise are not victories

If baseline medians fluctuate from 9.7–10.4 ms and candidate medians fluctuate from 9.5–10.2 ms, there is insufficient evidence of a meaningful real-world win.

You can run paired samples, confidence intervals/bootstrapping, or statistical tests, yet first ensure workloads, clocks, and conditions are sound. No p-value rescues a benchmark comparing two different jobs.

### 14.3. Never trust P99 from too few samples

With 30 samples, nearest-rank P99 nearly equals max and reacts wildly to outliers. Service tail latencies require large sample counts across comparable traffic windows plus queue/GC root-cause analysis.

### 14.4. Never hide tail regressions behind averages

A candidate might cut median from 8 to 6 ms while pushing p99 from 25 to 90 ms. For APIs with tail-latency SLOs, that fails despite higher throughput.

## 15. Amdahl's law: speeding up a small piece won't double the system

Suppose fraction `p` of total time speeds up by factor `s`, leaving everything else unchanged:

\[
S_{\mathrm{overall}}=
\frac{1}{(1-p)+p/s}
\]

For instance, a kernel takes 20% of request time (`p=0.2`) and speeds up 4× (`s=4`):

\[
S=\frac{1}{0{,}8+0{,}2/4}
=\frac{1}{0{,}85}\approx1{,}176
\]

Theoretical overall latency drops by ~15%, **not 75%**.

### 15.1. Amdahl is a directional model

The formula assumes remaining parts stay constant, execution is sequential in those proportions, and no new overhead enters. In reality, layout conversion, GC, contention, or concurrency shifts can change those shares. Never replace end-to-end measurements with Amdahl.

### 15.2. After optimizing, bottlenecks move

Cutting CPU compute can make network or queues the new bottleneck. Re-profile after changes; never keep optimizing the same kernel just because it used to be hot.

### 15.3. Optimize frequently executed paths

Saving 10 µs on a path called 100,000 times/s can outweigh saving 100 ms on a daily job. Yet if the daily job sits on a hard-deadline critical path, priorities flip. Weighting must come from product requirements.

## 16. Memory, allocations, and tail latency

A CPU-faster version can perform worse overall if it retains data longer or allocates oversized buffers.

### 16.1. Concepts to measure separately

| Metric | Question |
| --- | --- |
| Allocation rate | How many bytes/objects allocate per request or per second? |
| Heap used | How much managed heap is currently active? |
| External/ArrayBuffer memory | Are off-heap backing buffers large? |
| RSS | What is the process's resident memory? |
| Peak RSS/heap | Do spikes risk OOM? |
| GC time | How much time does the runtime spend in GC? |
| Retained set | Which objects/buffers remain referenced unnecessarily? |
| Buffer capacity | How much preallocated buffer memory sits idle? |
| Queue bytes | How much data awaits downstream processing? |

### 16.2. Preallocation can raise peak memory

Preallocating a 100 MiB scratch buffer per request cuts kernel allocations, yet 50 concurrent requests hold several GiB if each owns a workspace. A global pool instead requires synchronization and lifetime contracts to avoid cross-request overwrites.

### 16.3. Object pooling has costs too

Pooling can cut allocation rate while inflating live sets, introducing stale-reference bugs, and requiring thorough resets. For small short-lived objects, modern GCs handle churn well, so pools may not help. Keep pooling only when profilers prove net value and lifecycles are tested.

### 16.4. Zero-copy views can retain huge backing buffers

```ts
const packet = new Uint8Array(1024 * 1024);
const headerView = packet.subarray(0, 8);

// Holding headerView long-term keeps the whole 1 MiB backing buffer alive.
```

Copying 8 bytes into a tiny buffer cuts retained memory when only the header lives long. “Zero-copy” does not mean “less memory” across every lifetime.

### 16.5. Check backpressure

Streaming pipelines avoid holding an entire dataset in one array, yet if the sink slows while producers enqueue unboundedly, queues grow to OOM. Measure max bytes in flight, backlogs, retries, and latency—not merely encoding kernel throughput.


## 17. Numeric correctness: exact vs. approximate

Vectorized optimizations can reorder arithmetic and alter floating-point outcomes even when formulas look algebraically identical.

### 17.1. Money and identifiers normally must be exact

```ts
const exactTotal = 9007199254740991n + 10n;

if (exactTotal !== 9007199254741001n) {
  throw new Error("Exact total failed");
}
```

Never use `Float32Array` for large money sums or `Math.abs(expected-actual)<1` to ignore a one-unit error. If input values already lost precision when parsed into unsafe `number`, converting to `BigInt` later will not restore accuracy.

### 17.2. Simulation data can allow tolerances

When the domain permits approximation:

\[
|a-b| \le \varepsilon_{\mathrm{abs}}+
\varepsilon_{\mathrm{rel}}\max(|a|,|b|)
\]

```ts
function assertClose(
  expected: number,
  actual: number,
  absTol: number,
  relTol: number
): void {
  if (
    !Number.isFinite(expected) ||
    !Number.isFinite(actual) ||
    !Number.isFinite(absTol) ||
    !Number.isFinite(relTol) ||
    absTol < 0 ||
    relTol < 0
  ) {
    throw new Error("Invalid numeric comparison");
  }

  const distance = Math.abs(expected - actual);
  const allowed = absTol +
    relTol * Math.max(Math.abs(expected), Math.abs(actual));

  if (distance > allowed) {
    throw new Error("Difference exceeds tolerance");
  }
}
```

Tolerances must come from domain requirements, value magnitudes, iteration counts, and output specs. Never widen epsilon until tests turn green.

### 17.3. Invariants that stay exact even under SIMD

- Counts and entity IDs never shift wrongly.
- Every ID stays attached to its own position/velocity columns.
- Trailing tail elements are processed when `N` is not divisible by lane width.
- Never read/write past `activeCount`.
- No `NaN`/Infinity outside contract.
- No data races across partitions.
- If the app needs bit-for-bit deterministic replay, changing addition order may fail despite small numerical deltas.

Money, record counts, and identifiers never get relaxed tolerances just because a kernel uses SIMD.

## 18. Concurrency and lifetimes: hidden maintenance costs

Parallelism, buffer pooling, and reuse multiply the states a team must reason about.

### 18.1. Scratch buffer aliasing example

```ts
const scratch = new Float64Array(4096);

async function processA(
  input: Float64Array,
  sink: (data: Float64Array) => Promise<void>
) {
  if (input.length > scratch.length) {
    throw new RangeError("Input too large");
  }

  scratch.set(input);
  await sink(scratch.subarray(0, input.length));
}
```

If `sink` merely enqueues the view and resolves, another call can overwrite `scratch` before the consumer finishes reading it. That is a lifetime bug, not just a timing bug. Even a single event loop interleaves async tasks across `await`.

### 18.2. Ownership contracts must answer

1. Who allocates the buffer and who holds write rights?
2. May callbacks retain views past the call lifetime?
3. Does `await` confirm bytes were consumed or merely enqueued?
4. When is a buffer safe to reuse or detach?
5. Can parallel workers or async requests interleave?
6. Are copies required to isolate client/tenant data?
7. Can ECS structural changes invalidate stale row views?

Without clear answers, “reducing copies” creates subtle data corruption harder to reproduce than paying for a small copy.

### 18.3. Parallel kernels carry overhead

Parallel execution can raise throughput while adding:

- Partition scheduling and output merging.
- Locks/atomics or exclusive ownership.
- Ordering and nondeterminism.
- Error propagation and cancellation.
- Backpressure, queues, and per-worker memory.
- Concurrency tests and race detection.
- Harder replay/debugging for rare failures.

On small workloads, overhead can make parallel slower. With shared state, races corrupt results. Measure at realistic concurrency, not uncontended single-process runs.

### 18.4. ECS generations

Free lists and slot reuse cut allocations, yet entity handles storing only `index` point to the wrong entity once slots reuse. You need generation counters, cleanup, spawn/destroy/reuse tests, and valid-buffer bounds. These are built-in maintenance costs of the design, not optional extras.

## 19. Decision matrix: filter disqualifiers first

The table below is **purely illustrative**, not real benchmark figures:

| Property | A: Readable pipeline | B: Single loop | C: SoA & custom buffer |
| --- | ---: | ---: | ---: |
| Full-contract correctness | Pass | Pass | Fail: ID mismatch on sort |
| End-to-end p95 | 42 ms | 35 ms | 30 ms |
| End-to-end p99 | 85 ms | 70 ms | 120 ms |
| Peak RSS | 420 MiB | 390 MiB | 610 MiB |
| Throughput | 18k/s | 22k/s | 27k/s |
| Schema change cost | Low | Medium | High |
| Rollback ease | Yes | Yes | Complex |
| Test coverage | Baseline sufficient | Differential pass | Missing ID/tail tests |

### 19.1. Example hard constraints

Suppose the service specifies:

- Zero lost, duplicated, or mis-attributed business events.
- p99 ≤ 100 ms under published test load.
- Peak RSS < 512 MiB at target concurrency.
- Must support rollback within one release window.

Candidate C is disqualified immediately for correctness, and also breaches p99 and memory limits despite top throughput. Never let throughput points excuse hard-constraint failures.

### 19.2. A vs. B: weighing gains against maintenance

Among qualifying candidates, ask:

- Does 42→35 ms exceed noise?
- Does p99 85→70 ms hold under bursts and soak tests?
- Does it add extra modules, branches, or flags?
- How many tests must change per schema update?
- Does the gain satisfy an SLO or save real infrastructure cost?

With solid evidence and low cost, B is a strong candidate. If the difference disappears on common workloads, A may be the lower-risk choice.

### 19.3. Limits of weighted scoring

If an organization uses weighted scoring:

- Document metrics, units, normalization, and better direction.
- Record who picked weights and why.
- Run sensitivity checks when weights shift.
- Include measurement uncertainty bounds.
- Never add raw milliseconds and MiB together.
- **Never admit candidates failing hard constraints into weighted ranking.**

Another approach is **Pareto dominance**: prefer candidates no worse on important axes and better on at least one, once hard gates pass. When trade-offs conflict, decisions must reflect product priorities.

### 19.4. Thresholds for “worth adding complexity”

Teams may require custom pools or SoA conversions to deliver clear SLO, capacity, or cost improvements backed by owners, tests, and runbooks. There is no universal “10% faster” rule for every product; weigh product needs against change risk.


## 20. Total cost of ownership: look across the lifecycle

A change may save CPU seconds while costing extra engineering hours on every bug fix or schema upgrade.

Cost framework:

\[
TCO_{\mathrm{candidate}}=
C_{\mathrm{build}}+
C_{\mathrm{test}}+
C_{\mathrm{operate}}+
C_{\mathrm{change}}+
C_{\mathrm{risk}}
\]

This is not an equation outputting exact dollars without measured data. It reminds the team to account for all lifecycle costs rather than timing `elapsedMs` alone.

### 20.1. Initial build cost

- Designing layout and invariants.
- Writing serializers, adapters, data migrations.
- Writing reference algorithms and differential tests.
- Setting up benchmarks and telemetry.
- Reviewing ownership, concurrency, and security.
- Building feature flags, fallbacks, runbooks.
- Training maintainers.

### 20.2. Ongoing change cost

Suppose we add a `z` field to `Particle`:

**AoS:** often just add the property and update relevant logic.

**SoA:** typically add column `z`, allocation/growth, move/swap-remove, load/save, schema versioning, copies/transfers, world migration, and mapping tests. Code generation can cut manual boilerplate yet adds tooling dependencies.

Useful question: how many modules, tests, migrations, and review days does a small schema edit require?

### 20.3. Incident cost

A rare integer overflow or stale ECS handle can cause silent data corruption. Assess:

- Blast radius and affected records.
- Early detection capability.
- Reproducibility via seeds/checkpoints.
- Repair/rollback tooling.
- Recovery time.
- Cost of maintaining compatibility paths.

When risk cannot be reliably quantified, document assumptions, owners, and mitigations—never invent fake precision like a “0.713 risk score”.

### 20.4. Opportunity cost

Spending weeks on an SIMD kernel saving 2% of total time may starve a DB query taking 60% of latency. Before investing, use profiles and Amdahl's law to bound upside against backlog alternatives.

## 21. Six common DOP decisions

### 21.1. `map`/`filter`/`reduce` pipeline or a single loop?

**Expected benefit:** loops avoid intermediate arrays, potentially cutting GC and raising throughput.

**Cost:** fusing validation, filtering, and aggregation in one loop hurts readability and risks dropping elements or altering error policies.

**Selection criteria:** if baseline meets SLOs, keep the clear version. If profiling proves intermediate allocations are a real hotspot, test the loop with reference tests and measure end-to-end including validation.

### 21.2. AoS or SoA?

**Benefit:** SoA improves locality when systems scan a few columns across many entities and aids vectorization.

**Cost:** ID↔slot maps, capacity/active count, buffer growth, serialization conversion, stale views, and swap-remove.

**Selection criteria:** pick SoA when data persists across multiple systems, compute dominates packing cost, entity-membership correctness tests pass, and memory/latency stay within budgets.

### 21.3. Fresh objects or pools?

**Benefit:** cuts allocation rates for similarly shaped objects/buffers.

**Cost:** larger retained sets, incomplete state resets, stale references, concurrency hazards, and cross-tenant data leaks.

**Selection criteria:** pool only when allocation profiles confirm a bottleneck, with bounded capacity, exclusive leases, and release/reuse tests.

### 21.4. Copy or view?

**Benefit:** `subarray` or transferring buffers avoids payload copies.

**Cost:** aliasing, backing memory retention, lifecycle tracking, detached buffers, and data races.

**Selection criteria:** views shine inside clear single-phase ownership. Small copies sometimes save memory overall when views would pin giant buffers long-term.

### 21.5. Large batches or streaming?

**Large batches:** cut I/O overhead and boost throughput while raising peak memory, p99, and retry cost.

**Streaming:** caps working sets under end-to-end backpressure while adding framing, cancellation, and partial-failure semantics.

**Selection criteria:** sweep batch sizes, cap bytes-in-flight/concurrency, and compare throughput, p95/p99, peak RSS, and final outputs.

### 21.6. Scalar or SIMD?

**SIMD:** boosts arithmetic throughput in hot loops with compatible layouts.

**Cost:** tail handling, precision deltas, compiler/platform dependencies, and debugging complexity.

**Selection criteria:** keep scalar oracles; test lengths `0,1,w−1,w,w+1` where `w` is lane width; verify per-ID mappings, tolerances, and long-run drift. Measure AoS→SoA conversion too, not only the SIMD kernel.

## 22. Designing for maintainability

### 22.1. Separate boundaries from kernels

```text
Raw input / wire bytes
      |
      v
parse + validate
      |
      v
canonical domain data
      |
      v
pure or well-scoped processing kernel
      |
      v
encode / persist / external side effect
```

Separating stages lets you:

- Test input validation independently.
- Maintain a clear oracle for the kernel.
- Measure compute-only and end-to-end at exact boundaries.
- Decouple storage schemas from arithmetic loops.
- Preserve error policies and side effects when swapping implementations.

### 22.2. Document lifetimes and invariants in APIs

```ts
type Workspace = {
  values: Float32Array;
  activeCount: number;
};

/**
 * Preconditions:
 * - 0 <= activeCount <= values.length.
 * - Caller owns exclusive write access during the call.
 * - Values may be modified only within active range.
 *
 * Postconditions:
 * - Same activeCount and buffer shape.
 * - Every active element multiplied by 2.
 * - No view may outlive a workspace reuse boundary
 *   unless the caller explicitly copies it.
 */
function multiplyActiveByTwo(data: Workspace): void {
  if (
    !Number.isSafeInteger(data.activeCount) ||
    data.activeCount < 0 ||
    data.activeCount > data.values.length
  ) {
    throw new RangeError("Invalid activeCount");
  }

  for (let i = 0; i < data.activeCount; i++) {
    data.values[i] *= 2;
  }
}
```

Docstrings alone do not enforce ownership; back them with tests, code reviews, and API guards preventing callers from retaining invalid views. Note multiplying by two can overflow huge `Float32` values to `Infinity`; if non-finite values are disallowed, enforce and test matching pre/postconditions.

### 22.3. Name by semantics

`activeCount` differs from `capacity`. `eventId` differs from `orderId`. `amountMinor` differs from `amountVnd`. `committedCount` differs from `receivedAttempts`.

A misleading name can leave code “arithmetically right” yet functionally broken. Precise naming lowers both maintenance cost and bug risk.

### 22.4. Keep the reference algorithm for tests

A readable scalar version can remain as a test oracle even when production runs SIMD or SoA. When schemas evolve, update oracle and candidate together from a shared external contract.

You do not necessarily keep both paths active in production forever. Keeping multiple runtime paths multiplies branches, test surfaces, and migrations; keep long-term fallbacks only when strongly justified.

### 22.5. Pick just enough abstraction

An overly generic abstraction across every layout adds indirection and obscures profiles. Duplicating handwritten loops across 30 files raises schema-drift risk. Choose abstractions that centralize invariants, keep call sites simple, and leave hot paths measurable and tunable.

## 23. Rollout, observability, and rollback

An optimization succeeds only after running correctly under target production workloads and conditions.

### 23.1. Before release

- Lock reference tests and data contracts.
- Measure baseline under realistic load and contention.
- Pre-define hard constraints and benefit thresholds before checking results.
- Review buffer ownership, concurrency, schemas, and errors.
- Add metrics for performance, peak memory, and correctness.
- Prepare feature flags, fallbacks, and rollbacks.
- Assign owners and data-repair runbooks.

### 23.2. Shadow compute and canaries

**Shadow:** run the candidate alongside baseline without letting candidate outputs trigger side effects. Avoid double commits, cap duplicate compute cost, and log strictly per privacy policies.

**Canary:** route a fraction of traffic to the candidate, watching mismatches, error rates, p95/p99, throughput, heap/RSS/GC, retries, and queue bytes.

**Gradual rollout:** ramp traffic through gates. If correctness or SLOs degrade, halt and fall back safely.

### 23.3. Code rollback alone may not suffice

If an optimization also changes schemas, numeric precision, serialization, or ID formats, old code may fail to read data written by the new code. Prepare versioned decoders, expand–migrate–contract steps, checkpoints, or forward-fix plans.

Rollback readiness is a selection criterion: a fast candidate that cannot roll back safely carries higher risk cost.

### 23.4. Define go/no-go gates

Example gate:

1. Correctness: zero mismatches against domain invariants.
2. p99 latency: within published SLO.
3. Peak memory: sufficient headroom at high concurrency.
4. Errors/retries: no increase past threshold.
5. Benefit: gain clears noise and meets meaningful threshold.
6. Maintainability: tests, docs, runbook, owner, and rollback ready.

Never move gate thresholds after seeing benchmark numbers to make a candidate look better.

## 24. Case study in evidence-backed decision-making

A dashboard metrics service receives 98% small requests (< 1,000 records) and 2% large requests (100,000–500,000 records). Three candidates are tested:

| Metric (illustrative) | A: Declarative | B: Loop fusion | C: Custom SoA |
| --- | ---: | ---: | ---: |
| Correctness gate | PASS | PASS | PASS after fixing ID map |
| Overall request p95 | 20 ms | 19 ms | 21 ms |
| Overall request p99 | 90 ms | 70 ms | 86 ms |
| Large-request P99 | 260 ms | 190 ms | 130 ms |
| Peak RSS at 32 concurrent | 430 MiB | 400 MiB | 590 MiB |
| Allocated bytes/request | Baseline | −18% | −35% |
| Est. time to add a new field | 1 day | 1–2 days | 4–6 days |
| New risks | Low | Medium | High: ownership/packing |

Values in this table are purely for practicing reasoning; they are not real engine/hardware measurements.

### 24.1. Why can small-request p95 outweigh kernel speed?

Most small requests may be dominated by parsing/serialization/I/O. SoA adds pack/unpack steps that nudge overall p95 up, even though large-batch kernels speed up.

If product SLOs govern all requests, C cannot be selected solely because large-request p99 is fast. If large requests are a strategic tier with their own SLO, you might evaluate **size-based conditional routing**.

### 24.2. Yet routing adds costs of its own

A strategy like:

```text
if workload is small:
  use simple implementation
else:
  use optimized SoA implementation
```

also requires:

- Choosing a cutoff threshold amid noisy benchmarks.
- Keeping two code paths contract-identical.
- Inspecting input size/shape for routing.
- Testing both sides around the threshold boundary.
- Monitoring fairness, peak memory, and concurrency.
- Re-tuning thresholds as runtimes, hardware, or data distributions shift.

Often B is simpler while meeting every SLO. Avoid maintaining A, B, and C simultaneously just to win every micro-case if maintenance cost exceeds gains.

### 24.3. Illustrative decision

With a 512 MiB peak RSS cap at target concurrency, C in the table **fails the hard gate**. B passes correctness, improves p99, lowers memory, and keeps moderate change costs. Given reliable measurements, choosing B is far better justified than C.

If memory budgets expand and large requests become top priority, C can be revisited—backed by full-pipeline profiling proving gains outweigh ownership and packing costs.

### 24.4. Record conditions to revisit the decision

Good decisions carry explicit falsification triggers:

- If B's p99 fails to improve on production traffic, revert to A.
- If large workloads grow sharply and C's peak memory is fixed, re-evaluate.
- If frequent schema edits make B cumbersome, consider refactoring.
- If bottlenecks shift to the database, stop tuning kernels.

Revisit criteria prevent decisions from clinging to author preference.


## 25. Performance regression gates in the development lifecycle

Local benchmarks are only a point-in-time check. As software evolves over weeks and months, regression gates are needed.

### 25.1. Regression taxonomy

- **Correctness regression:** counts/IDs/values/error policies drift out of contract.
- **Performance regression:** latency, throughput, or CPU worsens on controlled workloads.
- **Memory regression:** peak RSS, retained set, allocation rate, or caches breach budgets.
- **Scalability regression:** looks fine at N=1,000 yet collapses at N=1,000,000 or higher concurrency.
- **Maintenance regression:** adding one field suddenly touches many files, adds complexity, or drops test coverage.
- **Operability regression:** metrics, tracing, rollbacks, or failure recovery grow fragile.

### 25.2. Which tests run where?

| Stage | Mandatory | Scheduled / optional |
| --- | --- | --- |
| Code review | Contract tests, input/edge validation, unit oracles | Data-model comparison / mutation tests |
| Standard CI | Deterministic correctness tests, lint/types, small smoke checks | Heavy stress tests if expensive |
| Dedicated CI benchmarks | Fixed hardware/runtime, multiple samples, controlled workloads | Quantile breakdown, deep profiling |
| Staging | End-to-end load, concurrency, queues, peak RSS | Failover, chaos/fault injection |
| Production canary | Correctness mismatches, SLOs, errors/GC/memory | Shadow compares, long-running soak |
| Periodic | Baseline drift, workload distribution, allocation profiles | Re-benchmark after runtime upgrades |

Avoid gating every PR on heavy benchmarks running on noisy shared CI machines. Use dedicated runners or justified wide regression bands while running correctness gates constantly.

### 25.3. Multi-size workload summary

A structured report:

```text
candidate: loop-fusion-v2
runtime: Node.js <measured version>
commit: <git sha>
hardware: <CPU/RAM/OS>
warmup: 100 rounds
samples: 100
sizes: [0, 1, 16, 17, 1000, 100000]
concurrency: [1, 8, 32]

correctness: PASS (scalar oracle + ID/value)
median: measured
p95/p99: measured
peak RSS: measured
GC time: measured
allocation rate: measured/profiled
end-to-end SLO: PASS/FAIL
```

Placeholders in this template are fields to populate with real data, **never pre-collected measurements**.

### 25.4. Regression gates never replace correctness tests

A version with faster median yet missing IDs in outputs must fail immediately. This lesson puts correctness gates first; performance thresholds apply only once the contract passes.

### 25.5. Measure diffs when schemas evolve

Adding new fields can alter:

- JSON size and parse cost.
- SoA pack/unpack cost.
- Memory footprint and cache locality.
- SIMD lane workloads.
- SQL queries and index behavior.

Whenever schemas change, re-run key benchmarks; old numbers may no longer represent current reality.

## 26. Writing decision records (ADRs)

An **ADR — Architecture Decision Record** or short decision doc can follow this structure.

### 26.1. Record template

```md
# Decision: Choosing batch processing strategy for <pipeline name>

## Context
- Hot path:
- Real workload and size distribution:
- Bottleneck confirmed by profiler:
- SLOs and memory limits:

## Mandatory contracts
- Cardinality / stable IDs / values:
- Numeric precision / error policy:
- Concurrency / transactions / retries:
- Security / input validation:

## Options
- A: baseline / why currently used
- B: candidate 1
- C: candidate 2

## Evidence
- Dataset, seed, runtime, hardware, commit
- Correctness tests and edge cases
- Kernel-only / boundary-inclusive / end-to-end
- p50/p95/p99 / throughput / CPU / memory
- Noise bounds, uncertainty, regression thresholds

## Maintenance cost
- New invariants and ownership
- Code paths/adapters/migrations
- Tests required when adding fields
- Debuggability, rollback, designated owner

## Decision
- Chosen:
- Rationale:
- Disqualifiers and trade-offs:
- Residual risks:
- Triggers to re-measure or roll back:

## Rollout
- Canary/shadow scope
- Go/no-go metrics
- Kill switch / incident runbook
```

This structure tells future readers not just **what was chosen**, but **why** and **when the choice stops holding**.

### 26.2. Separate facts, estimates, and hypotheses

- **Measured:** “p99 dropped from 85 ms to 70 ms on workload X, hardware Y, 100,000 requests”.
- **Estimate:** “adding a new field to SoA takes ~2–3 days”.
- **Hypothesis:** “better locality caused the speedup”.
- **Unknown:** “retry stream impact during a 30-minute storage lag”.

Label statements by certainty. Never present a CPU-cache hypothesis as proven fact without matching profiler evidence.

### 26.3. Choose primary metrics and guardrails

Example:

- Primary metric: end-to-end p99.
- Secondary metrics: throughput, CPU/event.
- Guardrails: exact counts/IDs/values, peak RSS, errors/retries.
- Maintainability gate: reference tests, docs, owner present.
- Rollback criterion: any domain mismatch or p99 breach.

Never swap primary metrics after seeing which candidate won another column.

### 26.4. Recording “do not optimize” is also valuable

If the baseline meets all SLOs and a change saves only 1% within noise, keeping simpler code is often the right call. Documenting the experiment prevents teams from repeating low-value optimizations later.

## 27. Mistakes to avoid

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Picking purely by one ms number | Ignores correctness, tails, memory | Hard constraints + multi-metrics |
| Measuring only compute kernels | Ignores parsing, packing, serialization, I/O | Measure full path |
| Dropping validation in candidate | Changes the task performed | Identical contracts for both |
| Comparing cold baseline vs. warm candidate | Unequal measurement conditions | Symmetric warm-up / alternation |
| Testing only 100-element inputs | Misses GC, caches, buffer growth | Multi-size workloads |
| Running once, reporting best time | Huge noise exposure | Multiple samples, median/quantiles |
| Estimating p99 from a handful of samples | Unstable | Enough samples / telemetry |
| Using `Float32` for money | Loses precision | Exact integers / BigInt |
| Comparing sums without IDs | Misses swaps and duplicates | Per-ID equality |
| Skipping SIMD tail elements | Incomplete yet fast results | Edge-length tests |
| Comparing `Set` while ignoring multiplicity | Misses duplicates | Multiset/uniqueness preconditions |
| Sharing scratch across async calls | Aliasing and corruption | Ownership / buffer leases |
| Assuming views retain no memory | Pins huge backing buffers | Audit lifetimes; copy when small |
| Unbounded pools | Retained memory climbs | Bounded pools |
| SoA omitting pack cost | Illusionary speedup | Boundary-inclusive benchmarks |
| Checking only average memory | Misses OOM spikes | Peak RSS/heap |
| Ignoring concurrency | Misses queues and races | Load test at target concurrency |
| Weighted scores forgiving logic bugs | Accepts broken software | Correctness is a disqualifier |
| No fallback | Hard incident recovery | Rollouts and kill switches |
| Keeping two paths forever | Bloats tests and tech debt | Set legacy retirement dates |
| Omitting hardware/runtime/seed | Irreproducible | Archive benchmark metadata |
| Optimizing by intuition | Hits wrong bottlenecks | Profile first, measure after |
| Not re-running after schema edits | Old benchmarks go stale | Regression suites |

## 28. Hands-on exercises

### Exercise 1 — Selecting under hard constraints

Candidates A, B, and C achieve throughputs of 10k, 12k, and 15k events/s. A and B preserve identity; C drops 0.01% of events. If contracts forbid event loss, can C be chosen for higher throughput? What step is required before re-comparing?

### Exercise 2 — Amdahl

A kernel takes 30% of request time and is sped up 3×. Compute overall system speedup under Amdahl's law and percentage latency drop assuming everything else holds constant.

### Exercise 3 — Kernel-only vs. end-to-end

AoS baseline takes 5 ms compute with no packing. SoA takes 2 ms kernel, 2 ms pack, and 2 ms unpack. What are the end-to-end times for this portion? Why is claiming “SoA is 2.5× faster” misleading out of context?

### Exercise 4 — Per-ID correctness gate

Input `(A,30),(B,70)`; output `(A,70),(B,30)`. Count, ID set, and sum all match. Write an assertion catching the bug.

### Exercise 5 — Float32 and BigInt

A candidate converts integer currency from `BigInt` to `Float32` to vectorize. What risks must be checked? When are tolerances allowed and when must the candidate be rejected?

### Exercise 6 — Lower p95, higher p99

A has p95=40 ms, p99=85 ms. B has p95=32 ms, p99=150 ms. The SLO requires p99 ≤ 100 ms. Which should be chosen and why?

### Exercise 7 — Pooling increases memory

An object pool cuts allocation rate by 25%, yet peak RSS rises from 400 MiB to 600 MiB under a 512 MiB container limit. Analyze the decision and adjustments to try.

### Exercise 8 — Copy or view?

A caller must retain an 8-byte header all day while a 64 MiB receive buffer can be freed after parsing. Should it use `subarray` or `slice`? Explain both allocation and retained memory.

### Exercise 9 — Batch size and retries

Batches of 10,000 records hit top throughput in happy-path tests, yet a slow sink can leave 50 batches in flight. At 5 MiB payload per batch, estimate retained payload and list uncounted memory regions. Propose quota/batch adjustments.

### Exercise 10 — Cache locality vs. I/O bottleneck

Profiling shows JSON parse takes 10%, DB queries 75%, and the SoA kernel 5% of total latency. The team plans a 4× kernel speedup. Roughly what is maximum overall benefit if everything else stays constant? Which area should be investigated first?

### Exercise 11 — Maintenance after schema changes

An SoA store has 8 columns and adds field `z`. List everything to check to avoid ID/value mismatches and estimate maintenance transparently. Why does counting added lines fall short?

### Exercise 12 — SIMD tails

An SIMD kernel processes 8 entities at a time. At N=17, an implementation processes only 16 entities. Why can microbenchmarks still look fast? Which tests and invariants are needed?

### Exercise 13 — Stale views in async code

A function puts a `subarray` of a scratch buffer onto a queue and reuses scratch before the queue writes the bytes. Describe the bug and two fixes with different trade-offs.

### Exercise 14 — Designing a reproducible benchmark

Write a benchmark plan comparing declarative, fused-loop, and SoA across small/large, sorted/shuffled inputs at concurrency 1 and 32. Specify metadata, warm-up, samples, correctness gates, performance metrics, and data forbidden in reports.

### Exercise 15 — ADRs and deciding not to optimize

A candidate improves median by only 1% ±3% noise, adds complexity, and needs a feature flag. Write a short decision and triggers to re-evaluate.

### Exercise 16 — Data format rollback

A new codec saves v2 snapshots in a different layout. Upon failure, v1 code cannot read newly written snapshots. Why is rolling back the binary insufficient? What preparation is needed before release?

<details>
<summary>Answer hints</summary>

**Exercise 1.** Never pick C when correctness is a hard constraint. Fix the bug and rerun unit/property/differential tests—especially count/ID/value—before re-benchmarking; throughput never excuses data loss.

**Exercise 2.** `S=1/(0.7+0.3/3)=1/0.8=1.25×`. Time drops from 100 to 80 units, a 20% reduction.

**Exercise 3.** AoS=5 ms, SoA=2+2+2=6 ms for these steps. The SoA kernel is 2.5× faster while the enclosing pipeline slows down; include parsing/serialization as applicable.

**Exercise 4.** Compare `eventId→amount` per ID against an oracle; sums and ID sets alone fail. Verify `A` equals 30 and `B` equals 70.

**Exercise 5.** Float32 loses precision, shifts numeric domains, risks overflow/rounding, and ID misalignment. Exact integer currency requires exactness with no tolerance. Use tolerances only for domains genuinely permitting approximation with error budgets.

**Exercise 6.** B breaches the p99 SLO and is disqualified despite better p95. Choose A if other constraints pass; or fix B and re-test.

**Exercise 7.** The pool breaks memory limits and must be rejected or fixed: bound pool size, shrink idle buffers after peaks, cap concurrency/size, check retained references. Measure p99 and RSS afterward, not allocation rate alone.

**Exercise 8.** `slice` copies 8 bytes into an independent buffer so the 64 MiB backing buffer can be reclaimed once unreferenced. `subarray` skips copying yet pins the entire backing buffer reachable; long-lived snapshots normally should copy.

**Exercise 9.** 50×5 MiB=250 MiB payload, excluding parse objects, retry copies, capacities, GC, and native memory. Cap max bytes-in-flight and concurrency, shrink batches, or add backpressure.

**Exercise 10.** Speeding 5% by 4× saves at most 3.75% total time: `1/(0.95+0.05/4)≈1.039×`. Prioritize investigating the 75% DB query if improvable.

**Exercise 11.** Add column allocation/growth, swap-remove, entity→index mapping, reset/reuse, serialization/schema migrations, buffer copies/transfers, mapping/activeCount/tail tests. Difficulty lives in invariants, lifetime bugs, and schema churn, not line count.

**Exercise 12.** Doing less work runs faster yet gives wrong outputs. Test `N=0,1,7,8,9,15,16,17`, active counts, per-ID identity, and trailing element values.

**Exercise 13.** Consumers read overwritten bytes; copy payload before enqueueing, or use exclusive leased buffers released only after the sink confirms bytes are no longer needed.

**Exercise 14.** Same inputs and logic, count/ID/value tests, fixed seeds/versions/hardware, warm-up, multiple samples, median/p95/p99, GC/peak RSS/throughput/end-to-end; concurrency 1/32 and realistic distributions. Never log secrets or PII in reports.

**Exercise 15.** Keep the readable baseline because gains do not exceed noise while maintenance cost rises. Re-evaluate if workloads/SLOs/bottlenecks shift, cleaner benchmarks emerge, or the candidate lowers complexity.

**Exercise 16.** v2 data is already persisted and v1 cannot parse it; prepare versioned decoders/migrations, dual-format compatibility, checkpoints, backups/forward-fix plans, or contract boundaries; test rollout/rollback beforehand.

</details>

## 29. Responsible optimization selection checklist

### Correctness

- [ ] Input/output contracts and error policies documented.
- [ ] Cardinality, IDs, values, ordering, and side effects specified.
- [ ] Hand-calculated unit fixtures and reference/differential tests exist.
- [ ] Property/metamorphic tests cover relevant cases.
- [ ] Tests cover null/invalid/overflow/large sums.
- [ ] Tests cover SIMD tails and AoS/SoA per-ID mappings.
- [ ] Concurrency, retries, idempotency, and buffer lifetimes tested where needed.
- [ ] Validation/security never skipped for speedup.

### Performance measurement

- [ ] Baseline, profiler, and bottleneck confirmed.
- [ ] Workload, data, runtime, and hardware recorded.
- [ ] Warm-up, multiple samples, and noise controls applied.
- [ ] Both kernel-only and end-to-end measured with explicit boundaries.
- [ ] Product-relevant throughput and p50/p95/p99 collected.
- [ ] Peak RSS, allocations/GC, and bytes-in-flight tracked where relevant.
- [ ] Cold/burst/steady-state and concurrency tested.
- [ ] Benefits clear noise and align with Amdahl bounds.

### Maintenance cost

- [ ] Explicit owner assigned to the implementation.
- [ ] Invariants and ownership documented.
- [ ] Tests exist for field additions and schema changes.
- [ ] Debugging/telemetry ready to spot regressions.
- [ ] Code paths and flags kept bounded.
- [ ] Benchmark docs and decision record archived.
- [ ] Gains justify development, testing, and incident risks.

### Operations

- [ ] Meets hard constraints and SLOs at target workload.
- [ ] Suitable feature flags, canary, or shadow strategy in place.
- [ ] Rollback/forward-fix plan ready if data schemas change.
- [ ] Kill switch and runbook prepared for mismatches.
- [ ] Regression tests run after runtime/compiler/hardware upgrades.
- [ ] Conditions to revisit or retire the optimization defined.

## 30. Glossary and conclusion

- **Correctness gate:** accuracy requirement that must pass before performance comparisons.
- **Hard constraint:** mandatory rule that cannot be traded off against another metric.
- **Latency:** time to complete a request/task between defined milestones.
- **Throughput:** tasks completed per unit time at a defined workload.
- **p95/p99:** latency distribution quantiles, sensitive to load and sample counts.
- **SLO:** Service Level Objective, a quantified reliability/performance target.
- **Baseline:** standard implementation/measurement used as the reference point.
- **Reference implementation:** simple, correct version serving as an oracle.
- **Differential testing:** comparing outputs of multiple implementations on identical inputs.
- **Property-based testing:** generating inputs to verify invariants.
- **Metamorphic testing:** checking output relationships under valid input transformations.
- **End-to-end benchmark:** measuring the entire meaningful product flow.
- **Allocation rate:** memory/bytes allocated per unit time.
- **Peak memory:** maximum memory observed during measurement; governs OOM risk.
- **Retained set:** memory kept reachable by active references.
- **Amdahl's law:** model bounding overall gain when optimizing one portion of work.
- **Pareto dominance:** no worse on key dimensions and strictly better on at least one.
- **Total cost of ownership:** build, change, testing, operating, and risk costs.
- **AoS / SoA:** Array of Structures / Structure of Arrays.
- **ECS:** Entity–Component–System.
- **SIMD:** Single Instruction, Multiple Data.
- **Backpressure:** throttling producers when consumers fall behind.
- **Ownership/lifetime contract:** who owns a buffer/view and when it stays valid.
- **Canary/shadow:** controlled rollout strategies to catch errors/risks early.
- **Rollback/forward-fix:** reverting to a safe version or fixing forward after data changes.
- **ADR:** Architecture Decision Record capturing context, evidence, and decision.

**Conclusion:** In DOP, optimizing layouts, batching, ECS, and SIMD can yield major gains, yet only when serving the same data contract and measured properly. **Correctness is an entry gate, never a weight offset by throughput.** Once past the correctness gate, weigh latency, throughput, CPU, GC, peak memory, and maintenance cost on representative workloads; document uncertainty, ownership risks, schema evolution, and rollback readiness. If an optimization makes code harder to understand without sufficient end-to-end benefit, keeping the simpler solution is a sound engineering decision.
