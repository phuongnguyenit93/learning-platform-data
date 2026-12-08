# Measuring Performance, Isolating Bottlenecks, and Verifying Improvement Gains

A program that produces right answers does not automatically meet usage needs: processing a file might take minutes, a query might crawl as data grows, or an API might respond snappily under light traffic yet overload at peak hours. Conversely, code that looks "optimized" might not make the overall application any faster. To improve performance on a sound footing, we must **measure first, locate the cause, make one controlled change, and remeasure**.

In the **Fundamentals Practice** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, this lesson combines algorithms, data structures, complexity, OS execution behavior, and network/database I/O to answer three questions:

1. **Where is it slow right now, by how much, and on what inputs?**
2. **Which operation or resource actually limits performance?**
3. **Does the change preserve exact outputs and yield meaningful gains under the same measurement conditions?**

The running example uses **Python 3.10+** and the standard library to compare two ways of filtering events against a blocklist of user IDs. The problem is small enough to run locally yet generalizes directly to web services, file pipelines, background jobs, and database queries.

## 1. Performance Is a Measurable Requirement

Avoid vague goals like "make it faster". A concrete requirement specifies **unit of work**, **inputs**, **execution conditions**, and **evaluation metrics**.

Example: "Given 50,000 events and 300 blocked IDs, finish filtering while preserving order within our processing budget; output must match the reference." Only after gathering baseline numbers can realistic targets be set.

Common metrics:

| Metric | What It Measures | Typical Use Case |
|---|---|---|
| **Latency** | Time to complete a single request or task | Search APIs, screen loads, order processing |
| **Throughput** | Work completed per unit time | Events/sec, requests/sec, records/sec |
| **CPU time** | How long the CPU actively executes instructions | Numerical compute, encryption, parsing |
| **I/O wait time** | Time spent waiting on disk, network, or database | File reads, API calls, DB queries |
| **Memory usage** | Current or peak memory footprint | Large file parsing, caches, indexes |
| **Other resources** | Bandwidth, open connections, storage space, energy | Distributed systems and production deployments |

**Throughput and latency are not equivalent.** A system may handle high concurrent throughput while individual users still wait a long time. As load approaches capacity, queues build up and latency spikes even while completed requests per second barely rise.

### Mean, Median, and Percentiles

Suppose 10 request latencies (in ms) are:

~~~text
10, 11, 12, 12, 13, 13, 14, 14, 15, 120
~~~

- **Mean:** 23.4 ms, heavily skewed by the single 120 ms outlier.
- **Median:** 13 ms, describing a typical request.
- **p95:** the 95th percentile, used to track slow tail requests. With a tiny sample of 10 values, p95 estimates vary by interpolation convention and are unstable; avoid over-interpreting them.

In real systems, p95 is reported over **many requests across a defined time window** for the same workload. State sample size, percentile method, and measurement scope. HTTP request p95 differs fundamentally from local function iteration p95.

## 2. Starting with a Correctness Contract and Measurement Boundary

Before optimizing, document **what may change** and **what must remain identical**.

In this practice, inputs are:

- `events`: sequence of user IDs generating events; duplicates may occur and original order must be preserved.
- `blocked`: sequence of IDs to exclude; duplicates may occur in this list.
- Output: sequence of events whose IDs are **not in** `blocked`, preserving original order and multiplicity of kept events.

Example:

~~~text
events  = ["U1", "U2", "U1", "U3", "U4"]
blocked = ["U2", "U4", "U2"]
output  = ["U1", "U1", "U3"]
~~~

Here `blocked` is a **membership exclusion set**, not a per-occurrence removal budget. Therefore converting `blocked` into a `set` **does not alter business output**, even though it deduplicates `blocked`. Conversely, if the contract required each entry in `blocked` to remove only one matching event, converting directly to a `set` would **break the contract**.

Conditions to verify:

| Input | Expected Output |
|---|---|
| `events = []` | Returns `[]` regardless of `blocked` |
| `blocked = []` | Returns a copy of `events` in original order |
| No events blocked | Output equals `events` |
| All events blocked | Empty list |
| Duplicate IDs in `events` | Preserves all occurrences of unblocked IDs |
| Duplicate IDs in `blocked` | Does not alter set-membership outcome |
| Case-sensitive string IDs | Follows Python string equality unless contract specifies normalization |

Defining exact outputs **before measuring** prevents "optimizing" by accidentally dropping work and returning wrong data.

## 3. Two Implementations of the Same Problem

### 3.1. Baseline: Linear Search in a List

~~~python
def filter_linear(events: list[str],
                  blocked: list[str]) -> list[str]:
    return [user_id for user_id in events
            if user_id not in blocked]
~~~

For every ID in `events`, `in` scans `blocked` until finding a match or reaching the end. Let `n` be event count and `m` be blocked list length:

- One membership check takes **O(m)** worst-case time.
- Filtering n events takes **O(n × m)** worst-case time.
- Output list memory is **O(k)**, where k is kept event count (k ≤ n).

If `blocked` is tiny, linear scanning can be very fast since no extra index is built. Once both n and m grow large, re-scanning `blocked` per event becomes a bottleneck.

### 3.2. Improved Version: Building a Set for Lookup

~~~python
def filter_indexed(events: list[str],
                   blocked: list[str]) -> list[str]:
    blocked_set = set(blocked)
    return [user_id for user_id in events
            if user_id not in blocked_set]
~~~

Python's `set` uses a hash table supporting **O(1) average** membership checks. Building the set from m items takes **O(m) average** time; scanning n events takes **O(n) average** time. Total expected time is **O(n + m) average**, trading **O(m) extra memory** for the set.

Read the caveats carefully:

- O(1) is **average cost**, depending on hash table implementation, hash distribution, and key hashability; it is not a strict constant-time guarantee for all adversarial inputs.
- User IDs here are **strings**, which are hashable. Unhashable types like nested `list`s cannot be placed directly in a set.
- This improved function builds the set **on every call**. Set construction cost must be included in measurements if the application rebuilds it each call.
- Output is still produced by **iterating `events` in original order**; never turn `events` into a set, which destroys ordering and duplicates.

### 3.3. Proving Both Versions Preserve Behavior

We can reason independently of measurements:

1. At every index i, both versions inspect the same `events[i]`.
2. "ID is in `blocked`" has the exact same truth value as "ID is in `set(blocked)`", since a set holds the exact distinct elements of `blocked`.
3. Therefore both keep or drop the event at index i identically.
4. Both traverse indices i in ascending order, yielding identical output lists including duplicate events.

To verify in code, test a small set of cases **with clear expected answers**:

~~~python
cases = [
    ([], [], []),
    ([], ["U2"], []),
    (["U1", "U2"], [], ["U1", "U2"]),
    (["U1", "U2", "U1"], ["U2"], ["U1", "U1"]),
    (["U2", "U2"], ["U2", "U2"], []),
    (["U1", "U2", "U3"], ["U4"], ["U1", "U2", "U3"]),
]

for events, blocked, expected in cases:
    assert filter_linear(events, blocked) == expected
    assert filter_indexed(events, blocked) == expected
~~~

This is **functional verification**. Execution speed is not yet measured and cannot be inferred from passing assertions.

## 4. Generating Reproducible Benchmark Data

A fair benchmark uses **the same data** and **the same output contract** for both variants. Generate synthetic data using a seeded pseudo-random generator, keeping generation **outside the timed span**.

~~~python
import random


def make_dataset(n_events: int = 30_000,
                 n_users: int = 5_000,
                 stride: int = 17) -> tuple[list[str], list[str]]:
    rng = random.Random(2026)
    user_ids = [f"U{i:05d}" for i in range(n_users)]
    events = [
        user_ids[rng.randrange(n_users)]
        for _ in range(n_events)
    ]
    blocked = user_ids[::stride]
    return events, blocked


events, blocked = make_dataset()

reference = filter_linear(events, blocked)
assert filter_indexed(events, blocked) == reference
~~~

With default arguments, the sample has 30,000 events, 5,000 possible IDs, and roughly 300 blocked IDs. This is **synthetic** data, not representative of every production workload. Also test other shapes:

| Shape | Purpose |
|---|---|
| n = 0, m = 0 | Empty input; exposes unnecessary set-building overhead |
| Very small n, small m | Checks fixed overhead of building the set |
| Large n, m = 0 | Nothing blocked; list scan may have little overhead |
| Large n, large m | Tests gain from reducing comparisons |
| Heavy event duplication | Checks correctness and skewed data patterns |
| Almost all events blocked | Changes output size and allocation cost |
| Almost no events blocked | Tests failed lookups that scan all of `blocked` |

Good practice tests **multiple dataset shapes** because data distribution (such as matches appearing early vs. late in `blocked`) directly impacts linear scan time. Never cherry-pick a single dataset where the new version looks best.

## 5. Controlled Timing Measurements

### 5.1. Choosing the Right Clock

In Python, `time.perf_counter_ns()` measures **elapsed wall-clock time** at high resolution, suited for short spans. Measurements may include OS preemption or resource waits. `time.process_time_ns()` measures process CPU time, excluding sleep; divergence between the two hints at non-CPU time, though it does not pinpoint the cause alone.

Never use wall-clock calendar time (current time of day) for microbenchmarks; clock sync adjustments can distort it. Also never rely on a single measurement.

### 5.2. Timing Harness for Both Variants

The code below builds on the functions defined earlier. It performs light warm-up, **alternates measurement order** to reduce bias, and reports median/min/max in **milliseconds** without printing events inside the timed loop.

~~~python
import statistics
import time


def benchmark_pair(events: list[str],
                   blocked: list[str],
                   rounds: int = 11) -> dict[str, list[float]]:
    methods = [
        ("linear", filter_linear),
        ("indexed", filter_indexed),
    ]
    samples = {"linear": [], "indexed": []}

    # Warm-up runs to reduce initial setup noise.
    for _, method in methods:
        method(events, blocked)
        method(events, blocked)

    for round_index in range(rounds):
        order = methods if round_index % 2 == 0 else methods[::-1]
        for name, method in order:
            start_ns = time.perf_counter_ns()
            result = method(events, blocked)
            elapsed_ns = time.perf_counter_ns() - start_ns

            # Keep result referenced: avoid measuring a wrong-contract stub.
            samples[name].append(elapsed_ns / 1_000_000)

    return samples


samples = benchmark_pair(events, blocked)

for name, values in samples.items():
    print(
        name,
        "median_ms =", round(statistics.median(values), 3),
        "min_ms =", round(min(values), 3),
        "max_ms =", round(max(values), 3),
    )

linear_median = statistics.median(samples["linear"])
indexed_median = statistics.median(samples["indexed"])

if indexed_median > 0:
    print("speedup =", round(linear_median / indexed_median, 2))
~~~

**Interpreting results properly:**

- **Median** reflects a typical run in this sample; **min/max** indicate variance. With only 11 samples, this is not yet an exhaustive statistical evaluation across all conditions.
- **Speedup = old time / new time**. A value of 2.0 means the new version finished 2x faster on this benchmark; values below 1 mean slower.
- **Percent time reduction = (old time − new time) / old time × 100%**. A 2x speedup corresponds to a 50% time reduction, not 100%.
- This measurement **includes set construction** inside `filter_indexed`. If the set is maintained and reused across many calls in production, benchmark index reuse separately per the actual data lifecycle.
- Run each comparison in as quiet an environment as possible: avoid heavy background jobs, and record Python version, OS, CPU, data sizes, and load conditions.

In interactive runs, garbage collection (GC), OS scheduling, and CPU frequency scaling add noise. Avoid disabling GC merely for prettier numbers if production runs with default GC.

### 5.3. When to Measure Preparation vs. Execution Separately

If the system receives a **fresh `blocked` list on every request**, total cost must include building the set:

~~~text
Cost per request = build set(blocked) + filter events
~~~

If `blocked` changes rarely and filters **thousands of event batches**, build the set once and reuse it:

~~~python
blocked_set = set(blocked)  # rebuild when blocked data changes


def filter_with_reused_index(
    events: list[str],
    blocked_set: set[str],
) -> list[str]:
    return [user_id for user_id in events
            if user_id not in blocked_set]
~~~

When evaluating reuse, **never ignore** cache-refresh/sync cost when the blocklist updates. A stale set runs fast yet returns wrong results. Define refresh timing and data consistency clearly.

## 6. Using Profiling to Locate Bottlenecks

**Benchmarking** answers "how long does the program or operation take?". **Profiling** answers "which functions consume that time?". The most frequently called function is not always the costliest.

In Python, `cProfile` records call counts and cumulative times at function granularity:

~~~python
import cProfile
import pstats

profiler = cProfile.Profile()
profiler.enable()

for _ in range(10):
    filter_linear(events, blocked)

profiler.disable()
pstats.Stats(profiler).sort_stats("cumtime").print_stats(15)
~~~

When reading reports, note:

- **ncalls:** number of calls to the function.
- **tottime:** time spent inside the function itself, excluding subcalls as accounted by the profiler.
- **cumtime:** cumulative time inside the function plus subcalls, useful for spotting expensive paths.
- Comprehensions or operations running mostly inside native C code may not break down per-comparison cost in the report. **A single profiler line does not prove root cause alone**; cross-check against the algorithm and test a targeted change.

**Do not confuse profiling with benchmarking:** profilers add instrumentation overhead, so never report timings measured **under a profiler** as production speedup numbers. Find hotspots with profiling, then benchmark uninstrumented execution.

### Distinguishing CPU, Memory, I/O, and External Bottlenecks

| Symptom | Hypothesis to Test | Follow-Up Verification |
|---|---|---|
| High CPU, time scales like n × m | Unsuitable loop/search algorithm | CPU profiling, Big-O review, test index structure |
| Heavy allocations, high peak memory | Unnecessary copies or large auxiliary structures | Track allocations, peak memory, batch processing |
| Low CPU yet high latency | Waiting on disk, network, DB, or locks | Time individual I/O calls, query logs, distributed traces |
| Query count scales with returned rows | Likely N+1 query pattern | Count queries, inspect DB execution plans |
| Slow only under many concurrent users | Queuing, lock contention, DB pool limits | Load testing, percentile latencies, throughput |
| Fast on small inputs, suddenly slow on large | Cache misses, paging, algorithmic/resource cliffs | Measure across sizes, check OS memory and limits |

**End-to-end** measurement usually matters more than microbenchmarking one function: if most time goes to waiting on a database, optimizing a Python loop barely improves user latency.

## 7. Measuring Memory and Resource Trade-Offs

Set-based lookup runs faster for heavy lookup workloads, yet stores an **extra hash table**. Output lists also occupy memory, and time Big-O never tells you absolute memory usage.

Python's `tracemalloc` tracks allocations managed by Python's allocator:

~~~python
import tracemalloc


def measure_peak_traced_bytes(method, events, blocked):
    tracemalloc.start()
    tracemalloc.reset_peak()

    result = method(events, blocked)
    _, peak_bytes = tracemalloc.get_traced_memory()

    tracemalloc.stop()
    return peak_bytes, result


for name, method in [
    ("linear", filter_linear),
    ("indexed", filter_indexed),
]:
    peak, output = measure_peak_traced_bytes(
        method, events, blocked
    )
    print(name, "peak_traced_bytes =", peak,
          "output_len =", len(output))
~~~

This measures **traced Python allocations during the span**, not total process **RSS**, and excludes some native or OS allocations. Comparing RSS requires OS-level process tools in realistic runs.

Measure on identical datasets and keep results alive long enough to validate correctness. Never mix `cProfile` or `tracemalloc` overhead into normal speed benchmarks: tracking allocations alters timing.

Typical trade-offs:

| Approach | Expected Time | Auxiliary Lookup Memory |
|---|---|---|
| `id in blocked_list` | O(n × m) worst case | No separate index |
| Build set and check | O(n + m) average | O(m) |
| Build set once and reuse across batches | One-time O(m), O(n) average per batch | O(m) retained across batches |

If memory is severely constrained and lists hold only a few items, the simple scan may still fit better. Decide based on **actual workload mix**, not a single Big-O formula.

## 8. From Local Gains to Whole-System Impact

An optimization can only speed up the fraction of time it touches. **Amdahl's Law** illustrates this bound.

Suppose a request takes **200 ms**, split as:

- 120 ms in the filtering algorithm (**60%**).
- 80 ms in reading data, networking, and other tasks (**40%**).

If we make filtering **3x faster** while other steps stay constant:

~~~text
Old time       = 120 + 80 = 200 ms
New time       = 120 / 3 + 80 = 120 ms
Speedup        = 200 / 120 = 1.67x
Time reduction = (200 - 120) / 200 = 40%
~~~

In general, when fraction `p` of original time speeds up by factor `s`:

\[
S_{\text{overall}} = \frac{1}{(1-p) + p/s}.
\]

Here `p = 0.6` and `s = 3`, giving `S = 1 / (0.4 + 0.6/3) ≈ 1.67`.

This is an **analytical model**, not measured output from the sample program. If building a set increases memory pressure, alters GC behavior, or triggers extra I/O, the "constant" components may shift too.

**Practical consequence:** prioritize steps that are both **expensive** and **improvable**. Cutting a 2 ms function to 1 ms accomplishes little while a DB query takes 800 ms.

## 9. Verifying Gains with Before/After Comparisons

An optimization report is trustworthy only when differences come from **identical evaluation conditions**. Establish baseline metrics and procedure, apply one main change, and remeasure.

The table below is **strictly a hypothetical example showing calculations**, not output from the sample script:

| Hypothetical Metric | Before | After | Interpretation |
|---|---:|---:|---|
| Batch processing median | 240 ms | 60 ms | 4x faster; 75% time reduction |
| Peak traced memory | 1.2 MiB | 1.8 MiB | +0.6 MiB, a 50% increase |
| Kept event count | 28,000 | 28,000 | Output matches on test dataset |
| Total request time | 310 ms | 130 ms | ~2.38x faster assuming other steps unchanged |

Even though filtering sped up 4x, **total request time** did not speed up 4x. The table is valid only when 240 ms and 60 ms cover the exact same unit of work, output rules, and documented load conditions.

### Benchmark Report Template

~~~text
Goal:
  Reduce event filtering latency while preserving order and output.

Environment:
  Python: [version], CPU: [model], OS: [version]
  Background load: [level], trials: [N]

Dataset:
  n_events: [n], n_blocked: [m]
  ID distribution: [description], seed: [if synthetic]

Procedure:
  Verify before/after outputs match.
  Generate data outside timed span.
  Warm up; alternate order; record every run.
  Measure time without profiler attached.
  Measure memory in a separate run.

Results:
  Before median: [... ms]
  After median: [... ms]
  Speedup: [...]
  Memory before/after: [...]
  Variance and outliers: [...]

Conclusion:
  Meets / misses target on measured workload.
  Limits: [untested sizes/loads].
~~~

If gains are only a few percent while measurement noise is comparable or larger, evidence is weak. Measure in a steadier environment, increase sample counts, or lengthen the work unit to reduce noise. When performance affects user experience, measure **latency under concurrent load** rather than only a single sequential call on a dev laptop.

### Watching Out for Regressions

Never optimize speed while neglecting other dimensions:

- **Correctness:** ordering, duplicates, empty inputs, invalid values.
- **Memory:** faster version could exhaust RAM when m is huge.
- **Consistency:** reused index may go stale when `blocked` updates.
- **Load resilience:** accelerating one stage can shift the bottleneck onto a DB or downstream queue.
- **Maintainability:** added complexity may not be worth marginal gains.

## 10. Root-Cause Analysis in Real Applications

### 10.1. Algorithmic Bottlenecks

Symptom: on the same machine and similar data shape, as n or m grows, runtime rises sharply faster than expected. Action: count operations, inspect nested loops or repeated linear scans, profile to pinpoint the function, and test a better data structure.

Here, switching from list to set **reduces expected comparisons**. Complexity theory justifies the change, yet real gains still require measurement.

### 10.2. Database Bottlenecks

Symptom: an API runs 1 query to fetch 100 orders, then runs 1 separate query per order to fetch customer names—**101 queries total**, even though application code looks light.

Checks: log query counts and durations, inspect DB execution plans (`EXPLAIN`/`EXPLAIN ANALYZE`), review indexes and scanned rows, batch or eager-load related data. **Simply adding indexes** does not speed up everything; indexes add write overhead and storage/memory cost.

### 10.3. Network and I/O Bottlenecks

Symptom: low CPU yet slow requests; traces show long waits on an API call or file read. Action: separately time connection setup, queries, data reads, decoding, and compute; distinguish payload size from round-trip count. Making 20 sequential API calls per request often improves far more by batching or cutting round trips than tuning local parsing code.

### 10.4. Concurrency Bottlenecks

Symptom: single requests are fast, yet p95 spikes as concurrent users rise. Inspect queues, lock contention, DB connection pool exhaustion, memory, and GC pauses. Load tests must specify **arrival patterns, concurrency, duration, and steady-state load**. Cranking concurrency blindly without verifying actual throughput misleads conclusions.

### 10.5. Optimization Shifts Bottlenecks

After cutting filtering from 120 ms to 40 ms, an 80 ms DB query becomes the new dominant step. This is normal: bottlenecks **move** as you optimize. Remeasure the end-to-end pipeline after every major change.

## 11. Common Mistakes

| Mistake | Why Conclusions Fail | Fix |
|---|---|---|
| Guessing bottlenecks by reading code | Complex-looking code may take negligible time | Gather baseline measurements and profiles first |
| Comparing variants on different inputs | Inputs may vary in difficulty | Use identical datasets and verify outputs |
| Counting data generation in one variant only | Measurement scopes differ | Define clear timing boundaries |
| Timing only set lookups, omitting set creation | Overstates gains if set is rebuilt per call | Include setup cost per real data lifecycle |
| Measuring once | OS/GC/cache jitter skews single runs | Repeat trials, inspect distribution, document environment |
| Reporting profiler numbers as benchmarks | Profiler instrumentation adds overhead | Profile to locate hotspots; benchmark separately |
| Reporting only a faster helper function | Users experience total end-to-end latency | Measure end-to-end and under realistic load |
| Looking only at mean, hiding slow requests | Few extreme outliers get averaged away | Track median, percentiles, and worst cases |
| Changing algorithms without re-verifying outputs | Can lose order, drop duplicates, or miss edge cases | Keep independent functional tests |
| Treating average-case Big-O as an absolute guarantee | Data skew and memory effects matter hugely | Check assumptions and measure multiple shapes |

## 12. Self-Practice Exercises

### Exercise 1 — Reading Improvement Metrics

A function takes 400 ms before optimization and 250 ms after, on identical inputs. Compute:

1. Speedup factor.
2. Percentage time reduction.
3. Against a 200 ms budget, did the new version meet the goal?

### Exercise 2 — Amdahl's Law and Prioritization

A service takes 500 ms: 300 ms waiting on DB and 200 ms in application processing. If application processing speeds up **4x** with DB time unchanged, what is the expected total time? Overall speedup? Which stage should be measured next?

### Exercise 3 — Verifying Correctness After Switching Structures

Given:

~~~python
events = ["A", "B", "A", "C", "B", "D"]
blocked = ["B", "B", "E"]
~~~

Write the exact output. Explain why converting **`blocked`** to a set preserves required behavior while converting **`events`** to a set can break the contract.

### Exercise 4 — Selecting Measurements

An API has a 35 ms median when called solo, yet 900 ms p95 under 300 concurrent users. Propose **at least three metrics or measurements** to separate app, DB, and queuing bottlenecks. Why is a local single-function benchmark insufficient?

### Exercise 5 — Spotting Benchmark Bugs

Someone writes:

~~~python
start = time.perf_counter()
events = generate_events()
result = filter_indexed(events, blocked)
print(result)
elapsed = time.perf_counter() - start
~~~

and compares `elapsed` against `filter_linear` timed on a pre-built `events` list without printing. Identify at least **three flaws** making the comparison unfair and explain how to fix them.

### Exercise 6 — Memory, Time, and Consistency

The `blocked` list holds millions of IDs, updates continuously, and multiple worker threads filter events concurrently. List at least three factors to evaluate before sharing one `set`. If RAM cannot hold the entire set, what measurements should guide the next design?

## 13. Answer Hints and Reasoning

**Exercise 1.** Speedup = 400 / 250 = **1.6x**. Time reduction = (400 − 250) / 400 = **37.5%**. At 250 ms, the new version **still misses** the 200 ms budget. Being faster than before and meeting requirements are two separate conclusions.

**Exercise 2.** New app processing = 200 / 4 = 50 ms. New total = 300 + 50 = **350 ms**. Overall speedup = 500 / 350 ≈ **1.43x**. Measure DB cost next since it now accounts for 300/350 ≈ 85.7% of modeled time. These numbers assume components are independent and do not interact.

**Exercise 3.** Output is **`["A", "A", "C", "D"]`**. `blocked` is a membership exclusion check, so `"B"` appearing twice in `blocked` does not change excluding `"B"`. Turning `events` into a set loses one `"A"` and breaks original ordering.

**Exercise 4.** Measure: (i) end-to-end request latency distributions, (ii) DB query counts and durations, (iii) connection-pool or lock wait times, (iv) throughput and queue depth, (v) CPU and memory over time. A single-function local benchmark misses concurrency, I/O waits, and resource contention, so it cannot explain a 900 ms p95.

**Exercise 5.** The indexed run includes **data generation**, includes **printing the full output**, likely uses **different input data**, and runs **only once** ignoring variance. Fix: generate data beforehand, verify both outputs match, time only the filter call without printing, warm up, and repeat under identical conditions.

**Exercise 6.** Evaluate: (i) set memory footprint, (ii) update rate and consistency model as `blocked` mutates, (iii) synchronization/contention across threads or processes, (iv) index build vs. reuse cost. If RAM is insufficient, measure **dataset size, lookup rate, update rate, latency budget, and RAM limit**, then consider batching, out-of-RAM indexes, or explicit trade-offs—never silently adopt a structure that returns stale/wrong results on updates.

## 14. Checklist for an Evidence-Based Optimization Cycle

| Question | What Must Be Done |
|---|---|
| Is there a performance target? | State target latency, throughput, or resource limit for a concrete workload |
| Is correctness clearly defined? | Contract, edge cases, and before/after output checks |
| Is the measurement boundary clear? | Distinguish function time, setup time, and end-to-end time |
| Are data scale and shape recorded? | n, m, distribution, duplicate rate, match rate |
| Is there a reliable baseline? | Repeated trials, consistent environment, timestamp/load logged |
| Is the bottleneck localized? | Profiling, I/O or query timings, complexity analysis |
| What assumptions does the fix rely on? | Index build cost, hashability, consistency, memory bounds |
| Were before and after measured fairly? | Identical data, identical metrics, no stray prints or generation inside timing |
| Are real gains verified? | Speedup, percent reduction, variance, memory, and end-to-end impact |
| Are regressions and limits checked? | Edge cases, large/small inputs, memory, concurrent load, correctness |

**Principle to remember:** a performance improvement is justified only when **outputs stay correct**, **the bottleneck was identified with evidence**, and **gains are measured on a meaningful workload**. Treat Big-O as a hypothesis generator, profiling as a hotspot finder, and benchmarking as verification under concrete conditions.
