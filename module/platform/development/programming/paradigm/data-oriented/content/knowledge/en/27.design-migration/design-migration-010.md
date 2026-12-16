# Choosing When to Stop Optimizing and Criteria for Reverting to a Simpler Design

In **DATA_ORIENTED_PROGRAMMING**, optimization is not an endless destination. Switching an object model to columnar structures, adding caches, splitting workers, adopting ECS, batching, or trying SIMD is worth doing only when it **solves a real problem** while preserving the data contract. Sometimes a new approach runs its kernel far faster yet increases total processing time due to conversion cost, pushes peak memory over budget, or multiplies debugging complexity. When that happens, **reverting to a simpler design** can be a better engineering decision than pushing further.

**Choosing when to stop optimizing and criteria for reverting to a simpler design** is the discipline of deciding based on **evidence of value, risk, total cost, and correctness**. It does not mean "giving up" or "always writing the shortest code"; it means knowing when further gains lack sufficient value, when a hypothesis has been falsified, and how to withdraw a complex design without corrupting data.

This lesson belongs to the **Design Migration** chapter of **DATA_ORIENTED_PROGRAMMING**, where we balance understandable data contracts and minimal mutable state against gains from memory layout, locality, ECS, batching, or SIMD. We will establish **stopping rules**, **rollback rules**, a Java 17 example of two equivalent paths, break-even calculations, a staged rollout plan, and a reusable project decision record.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **target met**, **diminishing returns**, **insufficient evidence**, and **regressions requiring rollback**.
- Pre-define budgets for **latency, throughput, CPU, memory, correctness, operational cost, and maintenance effort**.
- Separate **kernel-only**, **data conversion cost**, **end-to-end latency**, and **snapshot lifetimes** when evaluating designs.
- Use Amdahl's law and amortization models to bound how much an optimization can affect the whole system.
- Read benchmark distributions, variance, and a **minimum meaningful improvement threshold**, avoiding cherry-picking the fastest single run.
- Identify when to retain a simple model rather than migrating the whole system to SoA, ECS, buffer pools, complex caches, or SIMD.
- Write and verify two Java 17 processing paths with identical logical inputs, aggregations, and overflow policies.
- Design **shadow comparison, feature flags, canaries, and rollbacks** with consistent snapshots/revisions and zero double side effects.
- Distinguish changes reversible via configuration from changes **irreversible by code rollback alone**, such as schemas or data already persisted under a new contract.
- Write a decision record specifying **stopping criteria and reversion triggers before rollout**.

## 2. Stopping Optimization Does Not Mean Stopping Measurement

A system may already meet its SLOs at reasonable cost. Adding a distributed cache layer to shave a few average milliseconds can introduce stale-data bugs, invalidation complexity, extra infrastructure, and a risky rollback path. If the marginal benefit is small, keeping the legacy path is a **reasoned choice**.

Conversely, "fast enough right now" should never excuse ignoring warning signs: p99 exceeding thresholds, unbounded memory growth, hot-shard saturation, or contract violations during retries. **Correctness and safety** are baseline conditions; "fast enough" matters only once those hold.

| Condition | Suitable Decision | Rationale |
|---|---|---|
| Meets SLOs with headroom and reasonable cost | **Stop current optimization cycle**, keep monitoring | Marginal benefit does not justify effort/risk |
| Misses SLOs, bottleneck confirmed | Continue controlled experiments | Real problem and viable hypothesis |
| Faster kernel yet unchanged end-to-end | Stop or pivot to a different bottleneck | Current optimization misses target outcome |
| Difference smaller than measurement noise | Do not declare a "win"; gather more samples or keep baseline | Insufficient evidence |
| Candidate corrupts data or breaks ownership | **Do not ship / roll back** | Correctness is a hard gate |
| Candidate breaches memory or p99 budget | Roll back, narrow scope, or redesign | Violates operational constraints |
| Maintenance/recovery cost outweighs gains | Favor simpler design with clear contract | Total cost of ownership is too high |

**Stopping an experiment differs from stopping system monitoring.** Decisions hold only under current load, data, JDK, hardware, and requirements. Re-evaluate whenever workloads or SLOs shift.

## 3. Four Gates Before Every Optimization Decision

Every change can pass through **four gates**:

```mermaid
flowchart TD
    A["Proposed change"] --> B{"Gate 1: Same correctness contract?"}
    B -->|"No"| R1["Stop / fix first"]
    B -->|"Yes"| C{"Gate 2: Meets SLO and resource limits?"}
    C -->|"No"| R2["Do not release / roll back"]
    C -->|"Yes"| D{"Gate 3: Improvement exceeds noise and is meaningful?"}
    D -->|"No"| R3["Keep baseline, investigate, or stop"]
    D -->|"Yes"| E{"Gate 4: Benefits outweigh costs and risks?"}
    E -->|"No"| R4["Choose simpler design"]
    E -->|"Yes"| F["Canary with rollback"]
```

### Gate 1 — Correctness Is Non-Negotiable

Both approaches must obey identical contracts for IDs, ordering, `null`/missing, numeric units, overflow, deduplication, time, and write effects. Never call skipping validation or switching `long` to `float` an "equivalent optimization" if it alters results.

### Gate 2 — SLOs and Safety Are Hard Constraints

Better p95 does not excuse severe p99 spikes, OOMs, dropped events, or higher error rates. Hard requirements are **mandatory gates**, never averaged away against other metrics.

### Gate 3 — Measured Evidence

Gains must appear on representative workloads across multiple runs, reporting variance, configs, and conclusion limits. "3% faster in a single run" can easily be CPU frequency scaling, GC timing, or cache warmth.

### Gate 4 — Net Value

An 8% throughput gain requiring a new service, two caches, a backfill pipeline, and heavy on-call burden may **not be worth it** when SLOs are already met. This gate weighs debugging difficulty and team opportunity cost.

## 4. Start with a Simple, Trustworthy Baseline

Before testing SoA or ECS, maintain an implementation that is:

- **Readable** and easy to verify with unit tests.
- Defined over clear inputs/outputs with minimal hidden state.
- Free from arrays or buffers mutated concurrently by other consumers.
- Separated from side effects like DB writes or event publishing.
- Usable as an **oracle** or fallback path.
- Benchmarked under the exact same workload as the candidate.

Consider a service ingesting learning events and summing durations by `courseCode`. The simple path scans `StudyEvent` items, reads `courseCode` and `durationMs`, and updates accumulators. The experimental path constructs two primitive columns and executes the same sums. A baseline need not be maximally optimized to be useful: it must be **correct, observable, and affordable**.

### Contract Items to Lock Down

| Item | Example | If Left Unlocked |
|---|---|---|
| Group key | `courseCode` in `[0, C)` | Distinct keys could collide or merge |
| Unit | Non-negative `long` `durationMs` | One path uses seconds, another milliseconds |
| Count | Each valid event counted once | Retries/dedup change counts |
| Overflow | `Math.addExact` throws beyond `long` | Another branch silently wraps |
| Sorting | Results compared by `courseCode`, not `Map` order | Form differs despite equal logical values |
| Input snapshot | Both variants read the same revision | Differences caused by mutating source |
| Error behavior | Identical reject/record policy | One side skips work by dropping errors |
| Side effects | Only one branch commits real summaries | Shadow mode double-counts |

## 5. What Is "Good Enough" and an Optimization Budget?

Instead of "as fast as possible," pick thresholds suited to the system. Examples **purely illustrative, not production measurements**:

| Metric | Illustrative Acceptance Threshold | Verification |
|---|---|---|
| Batch completion p95 | At most `150 ms` at target load | Load test measured through commit |
| p99 | At most `300 ms` | Sufficient high-load samples; track queues |
| Throughput | At least `20,000 rows/s` | Count only successfully committed rows |
| Peak RSS | At most `2 GiB` per instance | Measure runtime/container across load window |
| Errors / correctness | Zero sum errors, zero lost/duplicate events | Golden/differential/replay tests |
| Resources | CPU and I/O within service budget | Telemetry under representative conditions |
| Deployment risk | Rollback and alerts defined upfront | Game day / canary |
| Engineering effort | Timeboxed experiment budget agreed | Team prioritization |

**Headroom** matters: barely staying under limits at average load and breaching at +20% traffic is rarely "good enough." Budget for **expected load distributions**, growth headroom, and early alerts before resource exhaustion.

An optimization budget can cap engineer-hours/weeks spent profiling and experimenting. When a path exceeds its budget without evidence of gains, explicitly **decide to continue or stop** instead of digging indefinitely.

## 6. Signals of Diminishing Returns

Across iterative measurements:

```text
Baseline → drop redundant copies → clear allocation reduction
         → sensible batching     → overhead drops
         → custom SIMD           → tiny, noisy difference
         → add new cache         → unchanged end-to-end
```

The first two steps often deliver major wins; later steps hit I/O, memory bandwidth, or another bottleneck. That is **diminishing returns**, though always verify with data rather than assuming from a diagram.

Common signals:

1. The next optimization targets a tiny fraction of total runtime.
2. Results flip positive/negative across forks or datasets with no stable gain.
3. Kernel CPU drops while end-to-end p95/p99 stays flat.
4. Saved runtime is smaller than projection-build or sync costs.
5. Peak memory, temp files, or queue counts grow hard to manage.
6. Deployment complexity and incident recovery time climb quickly.
7. The new path cannot retire the old path, leaving two systems alive long-term.

When these appear, re-examine **the hypothesis and goal**. Pivot to another bottleneck, stop, or simplify the candidate.

## 7. Amdahl's Law: Knowing Whole-System Improvement Bounds

Suppose a target kernel accounts for fraction `p` of initial end-to-end time. Speeding up that kernel alone by `s` times gives the ideal speedup:

```text
TotalSpeedup = 1 / ((1 - p) + p / s)
```

Illustrative **calculation only**:

- Parsing, I/O, queuing, and serialization take `80%` of time.
- Numeric kernel takes `20%`, so `p = 0.2`.
- Optimizing the kernel **4x** faster sets `s = 4`.

```text
TotalSpeedup = 1 / (0.8 + 0.2 / 4)
             = 1 / 0.85 ≈ 1.176
```

Whole-request speed improves only ~`1.18×` in the ideal model, nowhere near `4×`. Once adding SoA materialization overhead, real results can be even lower.

**Formula limits:** it assumes remaining phases stay constant with zero added overhead and identical load/concurrency. With multiple threads, memory bandwidth limits, GC shifts, or data skew, measure the full system.

### When Does Amdahl Trigger a Stop Decision?

If a kernel takes only `2%` of total time, even infinite speedup (`s → ∞`) caps total speedup at `1 / 0.98 ≈ 1.0204`—just ~`2%` time saved. If the team needs a 30% p99 cut, spending weeks optimizing a 2% slice is misaligned.

**Profile first** to pick high-leverage work rather than chasing attractive code or fashionable techniques.

## 8. Break-Even Point for Data Conversion

Data-oriented optimizations often pay an upfront cost to **build a new representation**.

Let:

- `B_A`: preparation cost for existing source A.
- `B_B`: build cost for representation B, including copy/layout conversion.
- `C_A`: time for one compute pass on A.
- `C_B`: time for one compute pass on B.
- `K`: number of passes reusing the snapshot before discard/refresh.

```text
T_A(K) = B_A + K × C_A
T_B(K) = B_B + K × C_B
```

When `C_B < C_A` and `B_B > B_A`, B wins on time if:

```text
K > (B_B - B_A) / (C_A - C_B)
```

**Illustrative calculation, not a benchmark measurement:** converting objects to SoA adds `30 ms` per snapshot, kernel A takes `8 ms`, kernel B takes `3 ms`. Then `K > 30 / (8 - 3) = 6`. At `K = 6` both break even in the model; you need **at least 7 uses** to come out ahead on total time.

If every request rebuilds the projection and runs **one pass** (`K=1`), B loses even with a much faster kernel. Conversely, if one batch persists across many system passes, large `K` amortizes conversion.

### Do Not Forget Costs Excluded from the Simple Formula

| Cost | Example | Risk If Ignored |
|---|---|---|
| Peak memory | Holding AoS and SoA simultaneously | OOM despite lower CPU time |
| GC / retention | Projections, dictionaries, caches | Heap climbs across batches |
| Versioning / invalidation | Source changes after projection build | Serving stale results |
| I/O resources | Backfills, writing replicas, shuffles | Breaching disk/network budgets |
| Sync & ownership | Buffer handoffs, read/write barriers | Data races or mutated snapshots |
| Maintenance & ops | Dual code paths, debugging, migrations | High bug-fix cost |

A CPU break-even point is **not automatically a total-cost break-even point**.

## 9. Complexity Cost Is Part of the Design

Not every risk fits in milliseconds. An optimization candidate typically adds:

- New state types, branches, lookup tables, or versioning rules.
- Extra invariants to maintain: matching row counts, dictionaries, buffer ownership.
- Harder failure modes: retries, task cancellation, timeouts, backpressure, snapshot restoration.
- Harder-to-observe mechanisms: SIMD lanes, archetype migrations, COW buffers.
- Concurrency/sync points risking data races, locks, or false sharing.
- New dependencies on JDK, CPU, compiler, or storage formats.
- Extra QA, CI, canary, on-call, runbook, and rollback work.

**Complexity is not a single number**, yet indicators include: number of equivalent paths maintained, migration cases, incident detection/recovery time (MTTR), intermediate data types, public APIs, and how many engineers genuinely understand the pipeline.

A practical question: **if tonight's on-call engineer has only 20 minutes during an outage, can they tell what data committed and safely restore state?** If not, performance gains must be truly substantial with matching operational tooling to justify the risk.

## 10. Set Minimum Improvement Thresholds Before Seeing Results

Suppose a team decides: "Replace the current read path only if the candidate cuts p95 by at least `10%` at target load, keeps p99 within budget, raises peak RSS by at most `5%`, and passes all data checks." These numbers **merely illustrate setting thresholds**, not universal targets.

Thresholds should be:

1. **Tied to real value:** what does a 1% p95 reduction actually buy for SLOs and cost?
2. **Agreed upon before** reading benchmarks to curb moving goalposts.
3. **Backed by sufficient samples:** distinguishing real gains from JIT, GC, OS scheduling, cache, and thermal noise.
4. **Bounded by guardrails:** correctness, error rate, p99, peak memory, and CPU never breach hard limits.
5. **Scoped to workload:** specifying `N`, hot-key skew, worker count, and input distributions.

If a candidate shows `+2%` amid `±5%` measurement variance, never declare victory. When SLOs are already met and optimization need is low, **keep the simple design** rather than benchmarking endlessly.

## 11. Reading Benchmarks: Never Cherry-Pick the Best Run

On Java/JVM, JIT warmup, GC, CPU frequency, and cache state sway numbers heavily. A fair experiment requires:

- Identical **JDK build, CPU, GC, heap, thread count**, and load conditions.
- Identical **logical inputs, seeds, sizes, and distributions**, never letting A process fewer rows than B.
- Identical timing scope: kernel-only vs. kernel-only, or end-to-end vs. end-to-end.
- Multiple runs and **independent forks**; JMH is well suited for Java microbenchmarks.
- Preventing dead-code elimination: return or consume verifiable outputs.
- Reporting variance and environment details, not just the best run.
- Checking correctness **before** timed loops rather than placing a heavy oracle on one side.

### Three Scenarios to Distinguish

| Outcome | Proper Interpretation |
|---|---|
| B is consistently faster, clears threshold, violates no guardrails | Justifies canary trial |
| Small gap, sign flips across forks | **Insufficient evidence**; refine benchmark or keep baseline |
| B wins kernel yet loses end-to-end due to conversion/GC | **Reject B** for the current path despite pretty microbenchmarks |

For tail latency, measure under **representative load** and avoid *coordinated omission* (load generators waiting for server replies before sending the next request). `p99` is noisy on tiny samples; never cite two-decimal percentages from a few dozen requests.

## 12. Stopping Rules via Verifiable Decisions

Define an explicit pre-experiment decision table:

```text
STOP_SUCCESS:
    Meets SLOs/correctness/resources with headroom;
    expected gain from further changes < meaningful threshold.

STOP_NO_EVIDENCE:
    After planned measurements, no reliable improvement appears;
    hypothesis lacks evidence or isn't worth further measurement.

STOP_WRONG_TARGET:
    Kernel optimization does not move end-to-end, or bottleneck shifted.

ROLLBACK_CORRECTNESS:
    Wrong outputs, contract drift, lost data, races, broken idempotency.

ROLLBACK_GUARDRAIL:
    Breaches p99/error rate/peak memory/cost or elevates operational incidents.

REASSESS:
    Workload, schema, JDK, hardware, or requirements changed materially.
```

These rules are not a blind automated script for every product. Teams must designate **decision owners**, scope, thresholds, and saved evidence. Crucially: **never move the goalposts after a candidate falls short**.

## 13. When Should You Revert to a Simpler Design?

"Reverting" is a constructive engineering decision whenever a candidate makes the system **harder to operate** without delivering sufficient value.

| Signal | Why Reverting Pays Off | Verification Check |
|---|---|---|
| No end-to-end improvement | Kernel is faster yet new overhead dominates | Same workload, identical timer start/end |
| Projection built for single pass | Conversion cost never amortizes | Actual reuse `K` below break-even |
| Large peak memory/GC spike | Retaining dual layouts, huge caches/dictionaries | Measure RSS, live set, allocations, retention |
| Stale data served | Projection/cache lacks revisions or invalidation | Query matching `sourceRevision`/`ruleVersion` |
| Aliasing/ownership bugs | Buffers reused before readers finish | Test buffer reuse, cancellation, concurrency |
| Excessive schema branching | Contract/rollback semantics get confusing | Test full reader–writer matrix |
| ECS structural churn too expensive | Add/remove components outnumber system scans | Profile real workload |
| Platform-bound, weak SIMD | Branches/masks, tail overhead, unsuitable dtypes | Measure on target CPU and verify correctness |
| Sharding adds hot-key/ops overhead | Shuffling and coordination outweigh compute | Measure skew, partial merges, I/O |
| Production bugs far harder to diagnose | Dual paths/state stores hard to reproduce | Incident reviews, MTTR, runbooks |

**Simpler does not mean "back to pure OOP everywhere."** You can keep immutable data and clear APIs while dropping a secondary cache; keep SoA for one hot kernel without forcing every domain object into columns; keep batching while removing an unhelpful worker pool.

## 14. Complexity Ladder from Simple to Advanced

When multiple solutions fit a problem, pick the lowest rung meeting requirements:

| Level | Design | Prefer When |
|---|---|---|
| **0** | Keep baseline; add tests/metrics | No bottleneck exists or SLOs are met |
| **1** | Extract pure functions, drop redundant copies/lookups | Obvious waste and small local change |
| **2** | Hot-field projection, primitive arrays | Repeated scans over the same data where locality matters |
| **3** | Batching and partial aggregation | Cuts call/write/shuffle overhead with backpressure |
| **4** | Dictionaries, multi-layer columnar layouts | Well-behaved key/value distributions reused repeatedly |
| **5** | ECS archetypes/chunks or vectorized pipelines | Systems share stable component queries with hot numeric math |
| **6** | Manual SIMD, complex sharding/parallelism | Proven bottleneck with full tests, ops tooling, and rollback |

This ladder is an **increasing-complexity guide**, not a mandatory journey. A big-data pipeline might need external sorting/sharding immediately; an ECS game might adopt archetypes on day one. Choose by workload, never by buzzword prestige.

### Never Optimize by Stripping Data Guarantees

Every level must preserve:

- **Correctness** across schemas, units, and precision.
- **Identity** across partitioning, sorting, and swap-remove.
- **Consistency** across columns and snapshots.
- **Ownership and publication timing** of buffers.
- **Recoverability** after retries, mid-run crashes, and schema migrations.

An implementation that speeds up by dropping validation, double-counting duplicate events, or mutating consumer snapshots **is not in the valid solution set** for speed comparisons.

## 15. Java 17 Example: Simple Baseline vs. Columnar Projection

We model a service aggregating study durations by course code. Two paths:

- **`direct`:** iterates a typed list of `StudyEvent`s, accumulating `count` and `durationMs` by key.
- **`column`:** builds a projection `int[] courseCodes` and `long[] durationMs` from **the exact same list**, then accumulates with identical rules.

This problem cleanly tests when to **keep the baseline**: for a single scan, allocating two arrays may not pay off; when the same snapshot is scanned repeatedly, projection may help. That is a **hypothesis**, not a claimed speedup.

### Demo Contract

1. `courseCode` is an integer in `[0, 64)`, used as an index into the totals table.
2. `durationMs` is a non-negative `long`; sums and counts use `Math.addExact` to catch overflow.
3. Each row in the demo is counted **exactly once**. Deduplication by `eventId` belongs upstream if required.
4. Neither variant mutates the source list or event values; the projection never exposes raw arrays externally.
5. Source and projection must share the same **revision**. The demo uses an immutable list without simulating concurrent updates.
6. Verification checks **every bucket count and sum**, not a single checksum that could hide swapped keys.

### Self-Contained Source Code

Save as `StopOptimizationDemo.java` using JDK 17:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class StopOptimizationDemo {
    private static final int COURSE_COUNT = 64;

    record StudyEvent(String eventId, int courseCode, long durationMs) {
        StudyEvent {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Invalid eventId");
            }
            if (courseCode < 0 || courseCode >= COURSE_COUNT) {
                throw new IllegalArgumentException("courseCode out of range");
            }
            if (durationMs < 0L) {
                throw new IllegalArgumentException("Negative durationMs");
            }
        }
    }

    // Internal result; arrays are not exported as immutable snapshots.
    private static final class Totals {
        final long[] counts;
        final long[] durationSums;

        Totals(int courseCount) {
            this.counts = new long[courseCount];
            this.durationSums = new long[courseCount];
        }

        void add(int courseCode, long durationMs) {
            counts[courseCode] =
                Math.addExact(counts[courseCode], 1L);
            durationSums[courseCode] =
                Math.addExact(durationSums[courseCode], durationMs);
        }
    }

    private static final class Columns {
        private final int[] courseCodes;
        private final long[] durationMs;
        final long sourceRevision;

        private Columns(
            int[] courseCodes, long[] durationMs, long sourceRevision
        ) {
            if (courseCodes.length != durationMs.length) {
                throw new IllegalArgumentException("Column length mismatch");
            }
            this.courseCodes = courseCodes;
            this.durationMs = durationMs;
            this.sourceRevision = sourceRevision;
        }
    }

    static Totals direct(List<StudyEvent> events) {
        Totals totals = new Totals(COURSE_COUNT);
        for (StudyEvent event : events) {
            totals.add(event.courseCode(), event.durationMs());
        }
        return totals;
    }

    static Columns project(List<StudyEvent> events, long revision) {
        if (revision < 0L) {
            throw new IllegalArgumentException("revision out of range");
        }
        int[] codes = new int[events.size()];
        long[] durations = new long[events.size()];
        for (int i = 0; i < events.size(); i++) {
            StudyEvent event = events.get(i);
            codes[i] = event.courseCode();
            durations[i] = event.durationMs();
        }
        return new Columns(codes, durations, revision);
    }

    static Totals fromColumns(Columns columns, long expectedRevision) {
        if (columns.sourceRevision != expectedRevision) {
            throw new IllegalArgumentException(
                "Projection does not match sourceRevision"
            );
        }
        Totals totals = new Totals(COURSE_COUNT);
        for (int i = 0; i < columns.courseCodes.length; i++) {
            totals.add(columns.courseCodes[i], columns.durationMs[i]);
        }
        return totals;
    }

    static void requireEquivalent(Totals a, Totals b) {
        if (!Arrays.equals(a.counts, b.counts) ||
            !Arrays.equals(a.durationSums, b.durationSums)) {
            throw new AssertionError("Two layouts produced different results");
        }
    }

    static List<StudyEvent> sampleData(int size) {
        List<StudyEvent> builder = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            builder.add(new StudyEvent(
                "EV-" + i,
                (i * 17 + i / 11) % COURSE_COUNT,
                (i * 31L) % 10_001L
            ));
        }
        return List.copyOf(builder);
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: direct|column queries"
            );
        }
        String mode = args[0];
        int queries = Integer.parseInt(args[1]);
        if (!(mode.equals("direct") || mode.equals("column")) ||
            queries < 1 || queries > 100) {
            throw new IllegalArgumentException("mode/queries out of range");
        }

        final long revision = 42L; // Simulated snapshot metadata.
        List<StudyEvent> source = sampleData(100_000);

        // Correctness check, NOT a benchmark.
        Totals baseline = direct(source);
        Columns projection = project(source, revision);
        requireEquivalent(
            baseline, fromColumns(projection, revision)
        );

        // Loop illustrates decision parameter K; NEVER use this timer
        // to claim speedup due to setup/validation and warmup.
        long observedRows = 0L;
        for (int i = 0; i < queries; i++) {
            Totals result = mode.equals("direct")
                ? direct(source)
                : fromColumns(projection, revision);
            for (long count : result.counts) {
                observedRows = Math.addExact(observedRows, count);
            }
        }
        long expectedRows = (long) source.size() * queries;
        if (observedRows != expectedRows) {
            throw new AssertionError("Missing or extra rows counted");
        }

        System.out.printf(
            "mode=%s queries=%d revision=%d rows=%d correct=true%n",
            mode, queries, revision, observedRows
        );
    }
}
```

Compile and run commands:

```text
javac StopOptimizationDemo.java
java StopOptimizationDemo direct 1
java StopOptimizationDemo column 1
java StopOptimizationDemo direct 20
java StopOptimizationDemo column 20
```

This is a **learning example**, not a benchmark executed during authoring. `correct=true` confirms only the checks inside this demo, not universal production correctness or which path runs faster.

## 16. Reading the Code: Why Might We Still Pick `direct`?

Both paths share **the exact same logical source** and the same operations:

```text
counts[courseCode] += 1
durationSums[courseCode] += durationMs
```

Both use `Math.addExact`, so overflow behaves identically. The difference is `column` pays a copy pass from source objects into arrays. The demo intentionally does **not** skip object reads during preparation.

| Property | `direct` | `column` |
|---|---|---|
| Kernel input | `List<StudyEvent>` | Two primitive arrays |
| Logical data | Same snapshot | Copied from that snapshot |
| Extra setup cost | None | One projection pass, retains two arrays |
| Aggregation | Scans all events | Scans all rows |
| Accumulator | Two `long[]` | Two `long[]` |
| Overflow rule | `Math.addExact` | `Math.addExact` |
| Optimal reuse count | Potentially better for few passes | Potentially better for many passes |
| Extra risks | Fewer intermediate structures | Revisions, memory, invalidation |

What the demo **leaves unsolved**:

- `sourceRevision=42` is simulated; production must pull it from an authoritative snapshot and prevent races between reading the revision and reading rows.
- Arrays inside `Totals` and `Columns` remain mutable; `Totals` is scoped to the demo. Publishing to multiple consumers requires **immutable snapshots** or defensive copies.
- The demo counts every row without detecting duplicate `eventId`s. Deduplication belongs upstream of both paths.
- No mixed-version schemas or backpressure exist; validate/upcast data and bound batches before large-scale use.
- `main` builds `projection` even in `direct` mode for correctness checks; **never use that for end-to-end comparisons** when a production option avoids building projections.

**Valid conclusion:** both paths are equivalent on the illustrative dataset, setting up the `K`-pass break-even experiment. **Invalid conclusion:** eyeballing Java line counts or terminal timings and declaring SoA faster everywhere.

## 17. Designing a Fair Benchmark for This Example

For reliable measurements, run three **separate** experiments:

| Experiment | What `direct` Measures | What `column` Measures |
|---|---|---|
| **Kernel-only** | `direct(source)` | `fromColumns(projection, revision)` already built |
| **Preparation-only** | No projection; record 0 or contracted equivalent prep cost | `project(source, revision)` |
| **End-to-end by K** | Same input + `K` passes of `direct` + result | Same input + build projection + `K` columnar passes + result |

**Never** compare end-to-end `direct` against kernel-only `column`. And never feed fewer rows to one branch, drop overflow checks on one side, or swap `long` for `int`.

### Methodological Recommendations

- Use JMH for Java kernels with `@Warmup`, `@Measurement`, `@Fork`, and consumed results; structure the `K`-pass experiment carefully against dead-code elimination.
- Build deterministic seeded datasets **before** timed regions and verify equivalence outside timers.
- Test small, medium, and large `N`; `K = 1, 2, 5, 10, 50`; varying hot-key skew and distinct key counts.
- Track allocations/op, GC, CPU, peak heap/RSS, and projection build time—not just `ns/op`.
- Check stability across forks, variance, and cache/working-set effects.
- Measure real-service end-to-end metrics including parsing, validation, queuing, I/O, commits, and request latency.

### Results Template to Fill After Measuring

```text
CPU/JDK/GC/heap: _______________________________________
Dataset: N=____, courses=____, hotKeyRatio=____, revision=____
Mode: kernel-only / preparation-only / end-to-end
K (passes on same snapshot): ___________________________
Warmup/forks/measurement: ______________________________
Correctness: PASS/FAIL; source unchanged: PASS/FAIL

direct    time/op=[not measured]  alloc/op=[not measured]  peakRSS=[not measured]
column    time/op=[not measured]  alloc/op=[not measured]  peakRSS=[not measured]
build     time/op=[not measured]  alloc/op=[not measured]
end-to-end p95/p99=[not measured]  throughput=[not measured]

Conclusion: insufficient measurements to pick the faster path.
```

Never fill in unexecuted numbers. Kernel numbers on one CPU/JDK cannot justify configurations across all servers or datasets.

## 18. Feature-Flag Rollback Rules: Never Break Business Logic

A fallback path is commonly gated by **configuration**:

```text
CONFIG:
  useColumnProjection = false  # Default to simple path

ON REQUEST:
  canonicalSnapshot = readValidatedSource()
  if useColumnProjection:
      projection = loadOrBuildProjection(canonicalSnapshot)
      result = aggregateProjection(projection)
  else:
      result = aggregateDirect(canonicalSnapshot)
  return result
```

This is a **conceptual sketch**, not complete production code. Conditions for toggling the flag to be truly safe:

1. Both branches obey **the exact same contract** and source of truth.
2. When toggling, in-flight requests stay on **one consistent snapshot**; never swap buffers mid-flight.
3. Projections carry `sourceRevision` and `projectionVersion` to avoid reading mismatched caches.
4. The `direct` path stays regularly tested throughout the rollback window.
5. Flag changes are audited and versioned: who toggled, when, and for which release.
6. Never let both branches **commit side effects** due to a misconfigured check.

**Feature flags are safe only for storage-compatible changes.** Once persistent schemas evolve past what legacy code can read, toggling a flag alone cannot read new records.

## 19. Shadow Mode: Comparing Without Doubling Side Effects

Before canarying, run the candidate in **shadow mode**:

```mermaid
flowchart LR
    A["Validated source revision R"] --> B["Baseline (only baseline commits)"]
    A --> C["Candidate (shadow)"]
    B --> D["Golden result / comparator"]
    C --> D
    D --> E{"Logically identical?"}
    E -->|"No"| F["Keep baseline, investigate"]
    E -->|"Yes"| G["Eligible for canary trial"]
```

Comparisons require:

- Identical `sourceRevision`, `schemaVersion`/upcaster, and `ruleVersion`.
- Identical dedup, timezone, rounding, overflow, and key grouping.
- Identical logical order, or order-independent comparison for maps/sets.
- Never letting shadow send emails, charge cards, publish domain events, or double-write to the DB.
- Bounded sampling if shadow raises load; when testing a subset, state the coverage scope explicitly.
- Categorizing mismatches without logging raw PII against policy.

Shadow mode verifies **equivalence**; it does not prove standalone candidate speed. Running both paths simultaneously alters CPU and memory pressure, so rely on **controlled canaries** for latency and resource conclusions.

## 20. Canary: Enable, Halt, and Recovery Criteria

Example rollout plan:

| Phase | Illustrative Candidate Share | Proceed or Halt Condition |
|---|---|---|
| Offline testing | 0% live traffic | Golden, property, replay, and benchmark suites pass |
| Shadow | Compute/compare only, no commits | Zero output errors, all diffs explained |
| Small canary | 1–5% explicitly routed traffic | Error, p99, memory, CPU guardrails hold |
| Stepped expansion | 10%, 25%, 50% | Sufficient observation window on representative load |
| Full traffic | 100% | Working fallback path retained |
| Retire old path | After retention/rollback window | Zero dependent consumers or backups |

Percentages are **illustrative rollout examples**, not rigid rules. Batch jobs can canary by partition/revision rather than traditional request percentages. For actions with irreversible side effects, canary on isolated targets/data before touching real outputs.

### Rollback Triggers Must Be Measurable

- **Immediate:** numeric discrepancies, ID/unit/dedup mismatches, update failures, data leaks, or ownership violations.
- **Operational thresholds:** error rate, p99, queue depth, peak RSS, GC pauses, commit latency, or retry counts breaching approved limits.
- **Cost:** CPU/storage/network growth exceeding budget without meeting goals.
- **Stability:** lack of conclusive evidence by the end of the observation window or trial budget.

Define **evaluation windows, minimum sample sizes, and noise handling upfront**; never cherry-pick a clean window to declare victory. If correctness guardrails break, halt immediately without waiting for statistical sample counts.

## 21. Code Rollback Differs from Data Rollback

Distinguish two kinds of changes:

**Read/pure-compute changes:** same schema, same source, temporary projections only. Toggling a flag reverts cleanly to the simple path as long as legacy code stays tested and no irreversible side effects occurred.

**Durable-state changes:** a new writer starts persisting v2 schemas, changing key IDs, shifting units, moving partitions, or altering the source of truth. Redeploying old code **does not** guarantee it can read newly written data.

Example:

```text
Day 1: New reader understands schemas v1 and v2.
Day 2: Writer switches to v2; v2 records commit.
Day 3: App rolls back to binary reading only v1.
-> Old app fails to decode already-committed v2 events.
```

### Rules for Durable Migrations

1. **Expand readers before writers:** active consumers must understand new schemas first.
2. **Retain raw records and provenance** for historical data needing replay/audit.
3. **Avoid lossy downgrades** when v2 carries fields or precision v1 cannot express.
4. **Checkpoints/idempotency:** rollbacks or retries never duplicate events or totals.
5. **Consistent source/cutover:** clarify which source, revision, and watermark are read after rollback.
6. **Test rollback candidates reading newly written data** in staging before cutover.

If a migration is **irreversible** by contract, state so explicitly and prepare verified backup/snapshot restores or **roll-forward** plans. Never write "rollback via feature flag" when no safe backward path exists.

## 22. Pruning Optimization Layers While Keeping Proven Value

Simplifying does not mean throwing away all prior work. Remove layers selectively:

```text
Current design:
  Event objects
    → projection columns
    → projection cache
    → batch scheduler
    → 8 workers
    → SIMD kernel
    → materialized summary

After measuring:
  Event objects
    → projection columns (when multi-scan)
    → 2 workers with private partials
    → summary snapshot
```

Every removal requires **output verification**. Reducing workers may cut locking/GC yet alter completion times; dropping a cache may raise read I/O; dropping SIMD may raise CPU on some workloads. Change **one factor per cycle** to isolate causes and preserve reversibility.

Strategy:

1. List active state, queue, cache, and dictionary layers.
2. Tag each layer with its **measured benefit** and **necessity**.
3. Pick a layer with low measured gain, high cost, and easy rollback.
4. Build a candidate without that layer; compare outputs, resources, and SLOs.
5. Canary; if successful, remove unneeded code, metrics, and resources per plan.

If nobody can explain why a cache exists beyond "benchmarks liked it back then," re-measure it against current workloads.

## 23. When Data-Oriented Design Is Genuinely Worth Keeping

Reverting is not always right. Clear signs to **retain an optimization**:

- The hot path dominates end-to-end time, and the candidate materially improves end-to-end latency or resource cost.
- Data is reused across many passes, amortizing SoA/projection build cost.
- Explicit contracts govern ownership, synchronization, schemas, snapshots, retries, and rollbacks.
- The task scans millions of contiguous integers with verified scalar/vector equivalence on target CPUs.
- ECS archetypes serve multiple systems over shared components with relatively infrequent structural changes.
- Partial aggregation/batching measurably reduces I/O/shuffle within bounded memory and backpressure.
- The simpler design **fails SLOs or resource limits** even after picking low-hanging wins.

Keep an optimization because it **proves ongoing value**, not because of past effort spent building it. **Sunk costs** add zero future value.

## 24. Specific Optimization Cases Needing Dedicated Criteria

### 24.1. SoA and Primitive Columns

**Stop or revert to AoS/simple records** when workloads read most fields of each object, materialization outweighs kernel savings, or dictionaries/versioning/invalidation cost too much. **Keep SoA** when systems scan few columns repeatedly over stable row alignments.

Always verify row indices, logical keys, null masks, and ownership. `LongBuffer` or contiguous primitive arrays do not automatically solve schemas or concurrency.

### 24.2. ECS / Sparse Sets / Archetypes

**Stop expanding ECS** when components add/remove constantly, systems touch tiny entity counts, or archetype moves and handle management exceed scan gains. **Keep ECS** when multiple systems run stable batched queries where profiles prove locality helps.

Reverting must preserve entity ID/generation mappings; never treat old dense row indices as identifiers after swap-remove.

### 24.3. SIMD / Vectorization

**Stop pursuing SIMD** if the kernel is minor, data has heavy branching/masking, tail overhead dominates, the runtime already auto-vectorizes well, or rounding/overflow differences violate contracts. **Keep** when vector paths uphold contracts and boost throughput on target hardware.

Never downgrade exact `long` math to `float` purely for wider lanes. Test `N = 0, 1, W-1, W, W+1` where `W` is the vector width of the execution path.

### 24.4. Batching, Partitioning, and Parallel Workers

**Shrink batching/concurrency** if waiting to fill batches, queues, or GC inflates p99; **simplify sharding/partitioning** if small files, metadata, or skew outweigh gains. Preserve ordering, backpressure, checkpoints, and idempotency. One slow, accurate worker beats eight workers double-charging transactions.

### 24.5. Caches, Pooling, and Snapshots

**Remove caches** when hit rates are low, invalidation is fragile, memory retention climbs, or query patterns shift. **Remove pooling** when GC handles short-lived allocations well and premature buffer reuse risks outweigh savings. Keep them only when telemetry shows material gains and ownership is enforced and tested.

## 25. Team-Level Decision Process

An engineer can run experiments, yet design decisions need clear owners and shared constraints:

| Role | Responsibility |
|---|---|
| Proposer | Writes hypothesis, baseline, datasets, and benchmarks |
| Data contract owner | Verifies schemas, nulls, units, IDs, retries, ownership |
| Operations owner | Verifies SLOs, resource budgets, alerts, and rollback |
| Reviewer | Checks for confounders, flawed measurements, maintenance risks |
| Decision owner | Chooses keep, iterate, stop, or roll back per published criteria |

Teams need not match these exact titles, yet **every responsibility must have an owner**.

### Three Decision Checkpoints

1. **Before coding the candidate:** is there a real problem, testable hypothesis, and budget?
2. **After benchmarks/shadow:** do gains clear thresholds while correctness and memory hold?
3. **After canary:** is the live system healthier, easier to operate, meeting SLOs, and safely reversible?

If every review concludes "let's keep tweaking" with no stopping bar, the optimization effort **lacks decision boundaries**.

## 26. Decision Record Template: Keep, Stop, or Revert

A template usable in code reviews or architecture evaluations:

```text
Task: __________________________________________________
Decision owner / date: _________________________________
Scale N, reuse count K, data distribution: _____________
Source of truth & snapshot/schema/ruleVersion: _________

Baseline: ______________________________________________
Candidate: _____________________________________________
Single variable under test: ____________________________
Equivalence contract (ID, unit, null, retry...): _______
Golden + differential + property tests: PASS / FAIL

SLOs / guardrails: _____________________________________
Minimum meaningful improvement threshold: ______________
Time/effort budget for experiment cycle: _______________
JDK/CPU/GC/threads/benchmark config: ___________________
Kernel-only + preparation + end-to-end: [not measured]
Variance / fork count / sample count: [not measured]
Peak RSS/GC/allocation / p95/p99: [not measured]
Added complexity (paths, caches, state, ops): __________

Decision:
  [ ] Keep baseline
  [ ] Continue one defined experiment
  [ ] Stop optimizing (goal met)
  [ ] Canary candidate
  [ ] Roll back / simplify
Rationale and scope limits: ____________________________
Feature flag / checkpoint / rollback path: _____________
Re-evaluation triggers (load/SLO/schema/JDK): __________
```

This record captures **negative outcomes as well**. An experiment finding no benefit remains valuable when it records test conditions, confounders, and why the team chose not to invest further.

## 27. Common Pitfalls

1. **Optimizing without a target:** chasing "faster" without knowing SLOs, load, or budgets.
2. **Watching only mean CPU or microbenchmarks:** ignoring p99, queues, GC, and end-to-end latency.
3. **Stopping from exhaustion rather than evidence:** missing leaks or data corruption.
4. **Continuing due to sunk cost:** ignoring low expected future value just because code was already written.
5. **Changing thresholds after seeing results:** rationalizing desired outcomes.
6. **Reporting the single best benchmark run:** ignoring variance and machine conditions.
7. **Comparing different inputs:** mismatched key skew, `N`, seeds, schemas, or revisions.
8. **Comparing kernel-only on one side against end-to-end on the other.**
9. **Ignoring conversion cost:** SoA wins the kernel while slowing the total path.
10. **Ignoring memory budgets:** holding AoS + SoA + caches pushes peak RSS past limits.
11. **Changing arithmetic during optimization:** using `float`/SIMD and corrupting large integers.
12. **Dropping validation/dedup for speed:** the two paths are no longer equivalent.
13. **Calling a feature flag a full rollback when writers already persisted new schemas.**
14. **Running shadow mode with double side effects:** both branches commit or publish.
15. **Comparing baseline and candidate from different `sourceRevision`s.**
16. **Keeping projections without invalidation:** consumers mistake stale results for current data.
17. **Pooling buffers without leases/ownership:** published snapshots mutate underneath readers.
18. **Adding workers without checking locks, false sharing, skew, and retries.**
19. **Treating ECS/SIMD as mandatory standards:** workloads may not fit.
20. **Not re-measuring after simplifying:** failing to verify which benefits stayed or vanished.
21. **Retiring old paths too early:** defects surface once fallback is gone.
22. **Deleting old code while backups/consumers still need old schemas:** breaks replay and recovery.
23. **Comparing throughput while ignoring batching wait or p99.**
24. **No designated owner for rollback triggers:** anomalies appear while nobody stops the rollout.
25. **Equating "no differences observed yet" with "guaranteed identical."**
26. **Endless tuning past SLO headroom:** wasting time on minor bottlenecks.
27. **Optimizing code at the cost of high operational risk:** ignoring debugging time, on-call load, and MTTR.
28. **Never re-evaluating when workloads or JDKs change:** old decisions go stale.

## 28. Practice Exercises

A system processes **50 million events/day** with a Java 17 baseline using `StudyEvent` records and a `Map` aggregating by `courseId`. After profiling, the team proposes:

- Moving to SoA to scan `durationMs` contiguously.
- Caching projections per `sourceRevision`.
- Replacing the grouping map with an `int[]` dictionary and indexed accumulators.
- Splitting batches across multiple workers and merging partials.
- Testing SIMD to accelerate the duration kernel.

Goals: preserve exact outputs and cut peak-hour p95 without breaching RSS/p99 budgets or complicating rollbacks. Some events arrive late, sources write v1/v2 schemas, and consumers do not deploy simultaneously.

### Part A — Define Stopping Thresholds

1. Define **SLOs and guardrails:** p95, p99, throughput, peak RSS, error rate, correctness, and zero lost/duplicated events. Set a minimum meaningful improvement threshold and mark these as **assumptions needing system-owner approval**.
2. Express `STOP_SUCCESS`, `STOP_NO_EVIDENCE`, and `ROLLBACK_CORRECTNESS` using measurable metrics. Which require immediate reaction vs. sufficient sample windows?
3. Suppose the kernel takes only 12% of end-to-end time. Compute maximum system speedup via Amdahl's law if the kernel became infinitely fast. Explain why you cannot expect a 50% p95 cut from kernel tuning alone.
4. Suppose building SoA takes 40 ms, the `direct` kernel takes 9 ms, and the SoA kernel takes 4 ms. Compute the minimum `K` for SoA to win in the simple model. Name two real-world costs omitted from that formula.

### Part B — Verify Alternative Designs

5. Run `StopOptimizationDemo.java`. Add tests for empty input, single key, many keys, zero durations, `long` sum overflow, and duplicate events. Explain why deduplication sits outside the aggregation kernel.
6. Design a JMH benchmark comparing `direct` and `fromColumns` over **the same logical source**. Separate projection cost, kernel cost, and end-to-end cost for `K = 1, 5, 20, 50`.
7. Create an input matrix with 64 balanced keys versus one hot key holding 80% of events; explain how conclusions shift with distribution at the same `N`.
8. Write a property test verifying **every bucket count and sum** matches across both paths, sources stay unmodified, and projections match `sourceRevision`.
9. Design tests for a `courseCode ↔ courseId` dictionary: versioning, durable IDs, invalidation, batches with distinct mappings, and v1/v2 schema transitions.

### Part C — When to Revert to Simpler Designs?

10. Suppose measurements show the SoA kernel is 25% faster while end-to-end improves 1% and RSS grows 15%. Using your thresholds, decide between baseline and candidate; cite evidence and risks.
11. Suppose scaling from 2 to 8 workers lifts throughput yet worsens p99 due to queues and one hot key. Propose an experiment reducing concurrency or adding local combining without changing layout at the same time.
12. A projection cache has low hit rates and rebuilds on every late event. Design a cache-free path preserving the source of truth and dashboard correctness.
13. If SIMD runs faster on one CPU yet differs due to float rounding or tail handling, can it ship? Define correctness criteria and a scalar fallback plan.
14. Design shadow execution keyed by `(sourceRevision, ruleVersion)`, ensuring only the baseline writes real summaries. Specify when comparisons are invalid because sources differ in revision.

### Part D — Rollout, Rollback, and Decisions

15. Draft a partition/traffic canary plan listing guardrails, owners, observation windows, and immediate halt triggers.
16. A producer already wrote schema v2, while the rollback binary reads only schema v1. Explain why disabling a feature flag fails and propose compatible readers, backups, or safe roll-forward steps.
17. Fill out decision records from section 26 for three choices: keep baseline, keep SoA projection only, or keep SoA + cache + 8 workers + SIMD. Never invent measurements; mark missing figures `[not measured]`.
18. Once SLOs are met with headroom, the team proposes spending another month for a 2% compute reduction. Analyze marginal value, opportunity cost, operational risk, and specific conditions under which continuing would make sense.

### End-of-Lesson Self-Evaluation Table

| Question | If Unanswered |
|---|---|
| Defined **right/wrong** and shared input sources for both paths? | Go back to contract testing |
| Measured **how much time the kernel takes** end-to-end? | Profile and time each phase |
| Accounted for **conversion cost and reuse count**? | Cannot pick SoA from kernel alone |
| Does the gain **exceed noise and hold real value**? | Do not claim candidate victory |
| Preserved **IDs, schemas, revisions, nulls, overflow, ownership**? | Candidate is invalid |
| Do **executable rollback triggers** exist? | Do not canary in production |
| Accounted for **maintenance and opportunity costs**? | Decision is incomplete |
| Are **re-evaluation triggers** set for SLO/workload shifts? | Design lacks adaptability |

**Self-check:** an SoA benchmark beating an object loop **does not prove SoA belongs in production** if column construction and snapshot retention outweigh savings. Likewise, "p95 met" is insufficient if p99, memory, or correctness fails. And a "rollback" toggle means nothing unless written data remains readable or a verified recovery procedure exists.

**Key takeaway:** data-oriented optimization is **a controlled sequence of decisions**, not a race to add complexity. Define **SLOs, guardrails, meaningful improvement thresholds, and effort budgets** upfront; test identical contracts on identical data, measure conversion, kernel, and end-to-end costs, and weigh variance alongside total cost. **Stop when goals are met or marginal returns fade; revert to a simpler design whenever a candidate causes regressions, breaks contracts, complicates operations, or fails to pay back its cost.** Keep rollback paths genuinely safe and continue monitoring to revisit decisions as workloads evolve.
