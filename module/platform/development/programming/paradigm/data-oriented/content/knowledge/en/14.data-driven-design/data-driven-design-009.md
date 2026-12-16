# Comparing Multiple Layouts Using the Exact Same Workload

## 1. From "Which Layout Is Faster?" to "Which Layout Fits This Job?"

In **Data Oriented Programming (DOP)**, data is described via explicit contracts, mutable state is controlled, and processing is separated from the data model. In performance-oriented data design, we also care how values are arranged in memory to serve frequent operations. A very misleading question is:

> "Is Array of Structures (AoS) or Structure of Arrays (SoA) faster?"

That question lacks context. If every operation needs all attributes of an entity, AoS can be advantageous. If we scan millions of entities using only two fields, SoA can load far less unnecessary data. If most requests look up random IDs, indexing and indirection cost can outweigh any AoS–SoA difference.

**No single memory layout wins across all workloads.** The right approach is:

1. Fix **the same logical data, same output contract, and same workload**.
2. Run equivalent operations on each layout.
3. Verify **correctness before measuring speed**.
4. Measure time, throughput, memory, build/conversion cost, and scaling behavior.
5. Choose based on real application criteria, not a benchmark rigged in favor of a favorite layout.

After this lesson, you will know how to design fair benchmark matrices, write semantically equivalent AoS/SoA examples, avoid common measurement pitfalls, evaluate index/ECS/AoSoA trade-offs, and make data-backed decisions.

## 2. What Must Stay Constant Under "Same Workload"?

A **workload** is the set of operations a system executes on data, along with frequencies, sizes, access distributions, and output requirements. It is not merely "running the same `for` loop."

For example, a learning service might execute every cycle:

- Scan all students' progress to compute statistics.
- Update scores and completed lesson counts for active students.
- Look up one student's progress by ID.
- Export data to an API or persist a snapshot.

Each operation hits memory differently: sequential scans, narrow column reads, multi-field updates, random ID access, and format conversion. Changing operation weights can reverse rankings across layouts.

### 2.1. Five Factors That Must Be Locked Down When Comparing

| Factor | What Must Be Identical or Explicitly Recorded |
|---|---|
| **Logical data** | Same row count, values, IDs, uniqueness, nulls, active ratio, and value distributions |
| **Operation semantics** | Same filter conditions, formulas, update counts, error policies, and consistency rules |
| **Operation schedule** | Same step order, read/write ratio, batch sizes, and query distribution |
| **Environment conditions** | Same hardware, compiler/runtime, optimization flags, thread count, and allocation policy |
| **Outputs** | Same record sets, post-update states, and aggregate metrics within allowed tolerance |

If the SoA version uses SIMD while the AoS version intentionally disables optimizations, the measurement may still inform a **full-system comparison**, yet you cannot attribute the speedup solely to layout. Keep **layout-only** comparisons distinct from **layout plus optimized algorithm** comparisons.

### 2.2. Same Semantics Need Not Mean Same Instruction Count

Switching AoS to SoA lets a program load fewer bytes or vectorize better. Forcing both programs to execute the exact same machine instructions would erase part of the very effect being evaluated. Therefore:

- **Preserve business goals and output invariants.**
- **Allow execution strategies to differ** when they represent valid design choices.
- **Record what changed**: layout, algorithm, indexing, batching, SIMD eligibility, or cache behavior.
- **Use multiple experimental groups** to isolate each change's effect.

Two `O(N)` implementations can still differ substantially in cache misses, instruction counts, branch prediction, and memory bandwidth. Big-O never replaces benchmarking.

## 3. Layouts to Put on the Scale

Suppose each entity has ID, position, velocity, and an active flag. There are several ways to represent the same values:

### 3.1. AoS — Array of Structures

~~~text
row[0] = [id, x, y, vx, vy, active]
row[1] = [id, x, y, vx, vy, active]
row[2] = [id, x, y, vx, vy, active]
...
~~~

**Pros:** an entity's fields sit adjacent, convenient when reading/writing whole entities and natural in APIs or per-object logic.

**Cons:** scanning a single field may pull cache lines full of unused fields. In JavaScript, an array of objects is not necessarily a contiguous binary struct array; understand the real runtime.

### 3.2. SoA — Structure of Arrays

~~~text
id:     [id0, id1, id2, ...]
x:      [ x0,  x1,  x2, ...]
y:      [ y0,  y1,  y2, ...]
vx:     [vx0, vx1, vx2, ...]
vy:     [vy0, vy1, vy2, ...]
active: [ a0,  a1,  a2, ...]
~~~

**Pros:** favors scanning/filtering a few fields, batching uniform-type elements, and vectorization.

**Cons:** must keep arrays synchronized in length and row position; processing a whole entity reads across multiple memory regions. Reordering or deleting rows must update every related column.

### 3.3. AoSoA — Array of Structures of Arrays

~~~text
block 0: x[0..7], y[0..7], vx[0..7], vy[0..7], active[0..7]
block 1: x[8..15], y[8..15], vx[8..15], vy[8..15], active[8..15]
...
~~~

**Pros:** combines block-level locality with per-field vector loads; can suit SIMD or batched kernels.

**Cons:** more complex indexing (`block = i / B`, `lane = i % B`), tail handling when element count is not divisible by block size, and efficiency depends on block size, ISA, cache, and queries.

### 3.4. Hybrid Layout (Hybrid / Hot-Cold Split)

~~~text
Hot columns: [id, x, y, active]       used every frame
Cold fields: [displayName, notes, ...] rarely read
~~~

Not **every** field must move to SoA. You can keep co-accessed fields in a contiguous group, push rarely used fields into a cold region, or keep a few small task-aligned groups.

### 3.5. ECS, Sparse Sets, Archetypes, and Columnar Data

- **ECS sparse set:** dense arrays for entities having a component, mapping ID to position. Fast component scans, at the cost of an indirection layer and mapping updates on delete.
- **ECS archetype / chunk:** entities sharing the same component set share chunks. Operations needing a subset of components scan matching chunks.
- **Columnar data:** separate buffers per column, optionally adding validity bitmaps, offsets, dictionary encoding, and compression for variable-length data.
- **Indexed layout:** main data lives in contiguous arrays/columns, while maps/sorted indexes speed up queries by ID or other attributes.

These options are not mutually exclusive. A system can use SoA inside ECS chunks alongside a hash map for ID lookups, or AoSoA for compute kernels before converting results to row-shaped API formats.

## 4. Designing Test Cases: Same Entity Set, Multiple Access Patterns

Pick an entity processing problem with six logical fields:

~~~text
Entity = {
  id: integer,
  x: float,
  y: float,
  vx: float,
  vy: float,
  active: boolean
}
~~~

Each entity has position, velocity, and active status. This illustrates columnar processing and closely mirrors position/velocity models in DOD/ECS.

Define three independent workloads:

| Code | Operation | Fields Needed | Characteristics |
|---|---|---|---|
| **W1** | Sum `x` for active entities | `active, x` | Full scan, few fields |
| **W2** | Update `x += vx*dt`, `y += vy*dt` for active entities and return checksum | `active, x, y, vx, vy` | Read/write scan across many fields |
| **W3** | Return selected entities from a random ID list | `id`/index and returned fields | Random access with indirect lookup |

For fair comparison:

- Use the **same N entities**, identical initial values, and identical active ratio.
- Use the **same `dt`**, `active != 0` condition, and identical calculation precision.
- Use the **same W3 lookup ID list**, including the same missing-ID rate.
- For W2, **restore the same snapshot before each measurement**; never let later trials run on already-mutated state.
- For W3, include index build cost in end-to-end scenarios or explicitly state that the index is prebuilt.
- Test multiple values of `N` rather than one scale: e.g., thousands, hundreds of thousands, and millions of entities.

### 4.1. Workload Weights Drive the Choice

Two applications sharing the same entity model may require different layouts:

| Hypothetical Application | Scan W1 | Update W2 | Lookup W3 |
|---|---:|---:|---:|
| Periodic analytics tool | 75% | 15% | 10% |
| Continuous simulation | 10% | 80% | 10% |
| Personalized lookup API | 15% | 10% | 75% |

These weights are **hypothetical inputs for designing benchmarks**, not measured statistics. In practice, derive weights from logging, tracing, or expected load profiles.

Optimizing W1 may not help apps dominated by W2 or W3. "This layout won the composite benchmark" is meaningful only if the benchmark reflects real application frequencies and goals.

## 5. Data Model and Two Representations in C++17

C++ is a fitting language here because `std::vector<T>` stores `T` elements contiguously, making the contrast between an array of structs and arrays of fields concrete. In JavaScript/TypeScript, achieving similar binary layout control requires typed arrays or `ArrayBuffer`, as `Array<object>` provides no such guarantee.

The code below is a reasonably complete example: both AoS and SoA are generated from **the exact same source data**, with W1/W2 kernels and equivalence checks.

~~~cpp
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct Entity {
    std::uint32_t id;
    float x, y, vx, vy;
    std::uint32_t active;  // 0 or 1
};

struct Columns {
    std::vector<std::uint32_t> id, active;
    std::vector<float> x, y, vx, vy;

    std::size_t size() const { return id.size(); }
};

std::vector<Entity> generateRows(std::size_t n) {
    if (n >= std::numeric_limits<std::uint32_t>::max()) {
        throw std::range_error("Too many IDs for uint32 example");
    }
    std::vector<Entity> rows;
    rows.reserve(n);
    for (std::size_t i = 0; i < n; ++i) {
        const auto u = static_cast<std::uint32_t>(i);
        rows.push_back({
            u + 1,
            static_cast<float>(i % 997) * 0.25f,
            static_cast<float>(i % 491) * 0.125f,
            static_cast<float>(static_cast<int>(i % 17) - 8) * 0.01f,
            static_cast<float>(static_cast<int>(i % 13) - 6) * 0.01f,
            i % 5 == 0 ? 0u : 1u
        });
    }
    return rows;
}

Columns toColumns(const std::vector<Entity>& rows) {
    Columns c;
    const auto n = rows.size();
    c.id.reserve(n);
    c.active.reserve(n);
    c.x.reserve(n); c.y.reserve(n);
    c.vx.reserve(n); c.vy.reserve(n);

    for (const auto& r : rows) {
        c.id.push_back(r.id);
        c.active.push_back(r.active);
        c.x.push_back(r.x);
        c.y.push_back(r.y);
        c.vx.push_back(r.vx);
        c.vy.push_back(r.vy);
    }
    return c;
}

// W1: reads only active and x.
double sumActiveX(const std::vector<Entity>& rows) {
    double sum = 0.0;
    for (const auto& r : rows) {
        if (r.active != 0) sum += r.x;
    }
    return sum;
}

double sumActiveX(const Columns& c) {
    double sum = 0.0;
    for (std::size_t i = 0; i < c.size(); ++i) {
        if (c.active[i] != 0) sum += c.x[i];
    }
    return sum;
}

// W2: updates under identical condition, formula, and order.
double advance(std::vector<Entity>& rows, float dt) {
    double sum = 0.0;
    for (auto& r : rows) {
        if (r.active == 0) continue;
        r.x += r.vx * dt;
        r.y += r.vy * dt;
        sum += static_cast<double>(r.x) + r.y;
    }
    return sum;
}

double advance(Columns& c, float dt) {
    double sum = 0.0;
    for (std::size_t i = 0; i < c.size(); ++i) {
        if (c.active[i] == 0) continue;
        c.x[i] += c.vx[i] * dt;
        c.y[i] += c.vy[i] * dt;
        sum += static_cast<double>(c.x[i]) + c.y[i];
    }
    return sum;
}

void checkEquivalent(const std::vector<Entity>& a,
                     const Columns& b) {
    if (a.size() != b.size()) {
        throw std::runtime_error("Row count mismatch");
    }
    for (std::size_t i = 0; i < a.size(); ++i) {
        if (a[i].id != b.id[i] || a[i].active != b.active[i] ||
            std::abs(a[i].x - b.x[i]) > 0.0001f ||
            std::abs(a[i].y - b.y[i]) > 0.0001f ||
            std::abs(a[i].vx - b.vx[i]) > 0.0001f ||
            std::abs(a[i].vy - b.vy[i]) > 0.0001f) {
            throw std::runtime_error("Data mismatch at row " +
                                     std::to_string(i));
        }
    }
}

using Clock = std::chrono::steady_clock;

template <class Layout, class Kernel>
std::pair<double, double> medianMs(
    const Layout& initial, Kernel kernel, int repetitions
) {
    std::vector<double> durations;
    durations.reserve(static_cast<std::size_t>(repetitions));
    double lastChecksum = 0.0;

    for (int rep = 0; rep < repetitions; ++rep) {
        // Restore from same snapshot, EXCLUDING copy time.
        auto working = initial;
        const auto t0 = Clock::now();
        const double checksum = kernel(working);
        const auto t1 = Clock::now();

        if (!std::isfinite(checksum)) {
            throw std::runtime_error("Invalid checksum");
        }
        lastChecksum = checksum;
        const auto ms =
            std::chrono::duration<double, std::milli>(t1 - t0).count();
        durations.push_back(ms);
    }
    std::sort(durations.begin(), durations.end());
    return {durations[durations.size() / 2], lastChecksum};
}

int main() {
    const std::size_t n = 1'000'000;
    const float dt = 0.25f;
    const auto rows = generateRows(n);
    const auto cols = toColumns(rows);

    // Check equivalence BEFORE benchmarking.
    checkEquivalent(rows, cols);
    auto rowsOnce = rows;
    auto colsOnce = cols;
    const double checksumRow = advance(rowsOnce, dt);
    const double checksumCol = advance(colsOnce, dt);
    checkEquivalent(rowsOnce, colsOnce);
    const double scale =
        std::max({1.0, std::abs(checksumRow), std::abs(checksumCol)});
    if (std::abs(checksumRow - checksumCol) > 1e-7 * scale) {
        throw std::runtime_error("W2 checksum mismatch");
    }

    auto [scanRowsMs, scanRowsSum] =
        medianMs(rows, [](const auto& data) {
            return sumActiveX(data);
        }, 9);
    auto [scanColsMs, scanColsSum] =
        medianMs(cols, [](const auto& data) {
            return sumActiveX(data);
        }, 9);
    auto [updateRowsMs, updateRowsSum] =
        medianMs(rows, [dt](auto& data) {
            return advance(data, dt);
        }, 9);
    auto [updateColsMs, updateColsSum] =
        medianMs(cols, [dt](auto& data) {
            return advance(data, dt);
        }, 9);

    std::cout << "sizeof(Entity)=" << sizeof(Entity) << " bytes\n";
    std::cout << "W1 rows (ms)=" << scanRowsMs
              << " checksum=" << scanRowsSum << "\n";
    std::cout << "W1 cols (ms)=" << scanColsMs
              << " checksum=" << scanColsSum << "\n";
    std::cout << "W2 rows (ms)=" << updateRowsMs
              << " checksum=" << updateRowsSum << "\n";
    std::cout << "W2 cols (ms)=" << updateColsMs
              << " checksum=" << updateColsSum << "\n";
}
~~~

Compile in an environment with a suitable C++17 compiler, for example:

~~~bash
g++ -std=c++17 -O3 -march=native comparison.cpp -o comparison
./comparison
~~~

**There are no default benchmark results for this example.** Run on your own CPU and report the measurement environment; timing outputs will vary by machine, compiler, data, and background load.

### 5.1. Correctness Controls in the Code

- `generateRows` produces identical IDs, positions, velocities, and statuses for both layouts; `toColumns` changes only storage layout.
- `sumActiveX` uses the exact same filter condition and summation order from row 0 to row `N-1`.
- `advance` performs the same update on both layouts; `checkEquivalent` verifies state after one step.
- Floating-point tolerances must fit the real application. With SIMD or parallel reductions that change summation order, bit-identical comparison is often unsuitable; meanwhile, **overly wide tolerances can mask bugs**.
- `medianMs` copies before each iteration to keep W2 from accumulating updates across trials.

### 5.2. Intentional Limitations of the Harness

This code is a **starting point for learning how to compare**, not yet a production benchmark suite. Copying data right before starting the timer can leave data "warm" in cache—important when trying to measure DRAM streaming. It can also introduce differences between layouts since different numbers of arrays are copied. Furthermore, the W2 updates may be optimized differently by the compiler; to test more fairly, measure across multiple `N`, inspect buffer states post-benchmark when needed, and use a profiler to inspect generated machine code.

For rigorous measurements:

1. Separate **warm-cache** measurements from **LLC-exceeding / DRAM streaming** measurements.
2. Alternate AoS and SoA execution order across rounds to reduce thermal/turbo bias.
3. Run more iterations and report distributions and dispersion, not just a single median.
4. Control CPU affinity, frequency, threads, and background load when the environment permits.
5. Compare end-to-end including build, conversion, and export costs in a separate benchmark.

## 6. Separating Kernel, Conversion, and Lifecycle Costs

Measurements often accidentally time only the "fastest part" of a new design:

~~~text
API receives objects/JSON
       |
       v
Validate and decode
       |
       v
Convert AoS -> SoA     <-- C_convert cost can be substantial
       |
       v
Run kernel many times  <-- often the only part benchmarked
       |
       v
Convert SoA -> objects
       |
       v
Serialize + return result
~~~

If in the real app each request runs the kernel exactly once before returning objects, conversion cost can outweigh computation savings. Conversely, if data stays in SoA across thousands of processing steps before export, conversion cost **amortizes across many uses**.

We can model this:

\[
T_{\mathrm{AoS}} = B_A + K_A \times R + E_A
\]
\[
T_{\mathrm{SoA}} = B_S + K_S \times R + E_S
\]

Where:

- `B`: time to load data and build layout/indexes.
- `K`: time for one kernel run on identical work.
- `R`: number of times the kernel is reused before data is discarded or fully replaced.
- `E`: time to export, serialize, or convert back to consumer-needed layout.

If `K_S < K_A` yet `B_S + E_S > B_A + E_A`, SoA pays off only when `R` is large enough:

\[
R >
\frac{(B_S+E_S)-(B_A+E_A)}
{K_A-K_S}
\quad\text{(when the denominator is positive).}
\]

This is an **ideal break-even threshold** formula. It omits GC, allocations, memory contention, data resizing, or maintaining indexes across updates. Use it as a way to ask questions, not an absolute prediction.

### Hypothetical Numerical Example

For illustration: building/converting to SoA adds 20 ms, each processing pass saves 0.5 ms, and export costs are equal. The break-even threshold is:

\[
R > \frac{20}{0.5}=40.
\]

If data is processed 5 times and discarded, kernel gains do not repay conversion cost. If processed 1,000 times, it may be worthwhile. **These numbers are hypothetical data for learning the formula, not actual AoS or SoA measurements.**

## 7. Measure Memory Cost Before Looking at Speed

In the C++ example:

- Each logical entity has six fields, all 4 bytes each: `id`, `x`, `y`, `vx`, `vy`, and `active`.
- AoS typically has `sizeof(Entity) = 24` bytes on common ABIs, though you should print `sizeof` to verify compiler padding and alignment.
- SoA uses six vectors, each element holding six 4-byte values: total payload is also roughly 24 bytes/row, **excluding spare capacity and vector metadata**.

For one million rows, ideal payload in both forms is roughly 24 decimal MB. Yet **bytes loaded per kernel can differ**:

| Kernel | Fields Used | Logical Bytes Read/Written (Minimum Estimate) |
|---|---|---|
| W1 – sum `x` if active | `active`, `x` | Roughly 8 bytes/row for SoA in this representation |
| W1 – same op on AoS | Two fields inside a 24-byte record | Sequential scan may pull cache lines holding unused fields |
| W2 – update position | `active`, `x`, `y`, `vx`, `vy` | Most fields per row, less column-pruning advantage |
| W3 – fetch entity by ID | Index and returned fields | Depends on index, access scatter, and fields needed |

"8 bytes/row" counts **logical value bytes** of `active` and `x`. It does not automatically equal DRAM traffic: cache lines, store traffic, write allocate, prefetching, and reuse make actual traffic differ. For W2, writes can trigger read-for-ownership; accurate bandwidth measurement requires proper profiling tools.

### 7.1. Index Footprint

If `id -> row` lookup is needed, a 32-bit position table uses **4 bytes per logical entry**. For ten million IDs, the 32-bit position array alone is 40 MB. Hash maps also carry buckets, keys, load factors, and allocator overhead, so never assume they consume only `4N` bytes.

Switching to SoA while adding extra indexes, caches, and temporary objects can make total footprint larger than AoS. Therefore measure:

- Payload memory.
- Spare capacity and padding.
- Metadata, validity bitmaps, offsets, indexes, and dictionaries (if any).
- Temporary memory during conversion/sorting/gathering.
- Peak RSS/heap, not only steady-state footprint.

## 8. Working Set, Cache Lines, and Locality Shift Rankings

One approach can win at `N=5,000` yet lose at `N=5,000,000` once the working set exceeds cache tiers.

~~~text
Small workload:
  all data / indexes can fit in L2/L3
  -> few cache misses; branch and loop overhead stand out

Large workload:
  working set exceeds LLC
  -> DRAM bandwidth, locality, and cache misses dominate

Random lookup:
  index cache line -> position -> data cache line
  -> dependent loads can dominate latency
~~~

### Spatial Locality

In scan W1, SoA places `x[0], x[1], ...` contiguously and likewise for `active`, making most loaded bytes useful to the query. AoS may load cache lines containing unused `y, vx, vy, id`. This is why the **hypothesis** favors SoA for W1.

### Temporal Locality

In W2, an entity has all its position/velocity updated at once. AoS places those fields side by side inside one record. If the kernel reuses an entity rapidly or caches are hot, AoS can compete well or even win depending on compiler codegen.

### Access Latency and Bandwidth

Scanning a large array usually issues many independent loads, utilizing prefetching and memory-level parallelism. Looking up an ID and then reading `data[position]` must wait for `position` before knowing the data address. Thus, **similar operation counts can yield vastly different latencies**.

L1/L2/LLC miss rates, DTLB misses, DRAM bytes transferred, and memory stalls help explain measurements. Never treat a single counter as absolute proof; counter names and semantics vary across CPUs.

## 9. Selectivity and Active Ratio Can Flip Results

Suppose `active` selects only 1% of rows. An SoA kernel can scan active flags contiguously and gather `x` or velocities only for selected rows. If 99% are selected, nearly every column must be loaded.

| Selectivity | What to Observe | Potentially Useful Strategies |
|---|---|---|
| 0.1% | Most rows rejected | Filter on compact metadata, late materialization |
| 10% | Significant fraction selected | SoA, bitmaps/selection vectors, or batching |
| 50% | Branches may be unpredictable | Branchless/vectorization if compiler and workload suit |
| 95–100% | Nearly all rows read/written | Sequential full scan, AoS/SoA depending on fields needed |

You cannot pick a layout from selectivity alone. Changing the active pattern also changes branch predictability: a block pattern `1111100000...` behaves differently from a random 50% pattern despite identical overall ratio.

### 9.1. ID Distribution and Physical Order

For W3, data may be looked up by:

- Nearly sequential IDs matching row order.
- Random, scattered IDs.
- Skewed distributions: 1% "hot" IDs receive 80% of requests.
- Range queries returning contiguous ID intervals.

Each produces different working sets and cache hit rates. Benchmarking ascending queries alone may accidentally measure a friendly scan rather than the **random lookups** the real app performs.

## 10. Same Logical Representation, Different SIMD Eligibility

SIMD (Single Instruction, Multiple Data) processes multiple elements concurrently. SoA often favors kernels of the form:

~~~text
for i in 0..N-1:
    x[i] = x[i] + vx[i] * dt
~~~

`x` and `vx` sit in two contiguous regions, enabling vector loads of multiple elements. In AoS, `x` and `vx` of adjacent entities sit one record stride apart, so vector loads may require shuffles/gathers or different compiler strategies.

Yet `if active` filtering, inter-element dependencies, aliasing, or unaligned layouts can block vectorization. Never equate "SoA = SIMD", nor assume compilers cannot vectorize AoS.

### What to Check?

- Did the compiler vectorize the kernel? Inspect vectorization reports or profilers.
- Does toggling SIMD, fast-math, or FMA flags change results?
- Does arithmetic error shift due to summation order or fused operations?
- Is throughput bound by CPU compute or memory bandwidth?
- Is tail handling correct when element count is not divisible by vector width?

**Fair comparisons must document compiler flags and floating-point semantic differences.** For instance, enabling `-ffast-math` can alter rules for NaN, infinity, reassociation, and precision; never enable it arbitrarily for only one variant.

## 11. Same Data Plus an Index: Gains and Losses

When W3 looks up random IDs, neither an AoS nor an SoA array solves ID-to-position mapping on its own. Both may need an external index:

~~~text
logicalId -> position
               |
               +-> rows[position]         (AoS)
               |
               '-> cols.x[position] ...   (SoA)
~~~

If the AoS benchmark uses `unordered_map` while SoA accesses a pre-known position directly, the two **are not doing the same work**. To compare layouts:

1. Give both **the same `ID → position` mapping**, or include lookup in both.
2. Measure **index lookup** separately from **payload gather**.
3. In end-to-end tests, include index build/maintenance cost.
4. If one layout supports a cheaper index due to its structure, treat that as a system advantage while explicitly noting the architectural change.

### 11.1. Cost of Indirection Layers

~~~text
id -> hash bucket -> position -> chunk -> column -> value
~~~

Each hop can add a metadata read and a memory dependency. Even so, an index avoiding a scan of millions of elements usually pays off. Comparisons should evaluate **total query cost**, not merely "there is one extra dereference."

### 11.2. Maintaining Indexes When Data Changes

Deleting an entity via swap-with-last shifts the last entity's position. You must update `id → position` and every related column. In ECS sparse sets or archetypes, this is a key invariant.

A layout that reads very fast yet has expensive index updates may perform poorly on write-heavy workloads. When measuring W2 or W3 in dynamic systems, include additions, deletions, compaction, sorting, and index rebuilds.

## 12. AoSoA and Block Size as an Experimental Variable

AoSoA splits data into small blocks. With block size `B`, logical index `i` splits into:

\[
\text{block}=\left\lfloor\frac{i}{B}\right\rfloor,
\qquad
\text{lane}=i\bmod B
\]

Example:

~~~text
AoSoA B = 4
Block 0:
    x: [x0 x1 x2 x3]
    y: [y0 y1 y2 y3]
    vx:[v0 v1 v2 v3]

Block 1:
    x: [x4 x5 x6 x7]
    y: [y4 y5 y6 y7]
    vx:[v4 v5 v6 v7]
~~~

Block size may be tuned for vector width, cache line size, intra-kernel reuse, or chunk sizing. Blocks that are too small raise metadata/indexing overhead; blocks that are too large separate hot fields or inflate the working set before reuse.

**Never hardcode B to a "standard" number from another machine.** Benchmark several `B` values on target hardware with the same workload and data. If the program uses both CPU and GPU, optimal layouts per device may differ, requiring conversion and sync.

## 13. ECS, Archetypes, and the Set of Entities Actually Processed

One benefit of ECS is that systems iterate only over entities possessing the components a task needs. For instance, a movement system needs `Position`, `Velocity`, and `Active`, while a UI system needs `Label` and `Avatar`.

In a large-object model, each entity may hold many fields unused by movement. In ECS:

~~~text
System Move:
  query(Position, Velocity, Active)
  -> iterates only matching archetypes/chunks

System UI:
  query(Label, Avatar)
  -> uses a different component set
~~~

This changes not only layout, but also **the set of elements scanned**. When comparing:

- If ECS skips entities lacking `Velocity`, the AoS version must apply the same criteria.
- If ECS pre-maintains matching entity lists, measure the cost of maintaining those lists when components change.
- When entities frequently add/remove components, archetype transitions cause copies/moves.
- With sparse sets, reading components may require an `ID → position` lookup.

Benchmarking only a hot movement system while ignoring component creation/migration and other systems' queries **is insufficient to conclude the entire ECS architecture is faster**.

## 14. Read-Heavy vs. Write-Heavy Demand Different Models

| Characteristic | Potentially Favorable Layout | Price Paid |
|---|---|---|
| Scanning a few attributes of many rows | SoA / columnar / hot-cold split | Keeping columns synced; may need gather for whole-entity access |
| Updating all fields of each row | AoS or AoSoA blocks | May load rarely used fields in other kernels |
| Continuous entity add/delete | Structures supporting dynamic insert/delete and indexes | Fragmentation, data movement, mapping maintenance |
| Large, mostly read-only dataset | Columnar, compression, dictionaries, selective indexes | Build/conversion cost and delta writes |
| Random queries by ID | Map / direct table / handle + payload | Cache misses and index memory |
| SIMD batches on shared fields | SoA / AoSoA | Format conversion, mask/tail handling |

An application may need two layouts coexisting: row-oriented source data for transactions and a columnar replica for analytics. Yet then you must address **sync lag** and **consistency between replicas**, not only scan speed.

### 14.1. Snapshots and Conditional Updates

If a pipeline builds a columnar snapshot `version=8` from source data, state clearly what point in time the snapshot represents. Readers must never accidentally mix version-8 columns with a version-7 index. An atomic publish across the dataset bundle, copy-on-write, or a versioning protocol prevents such errors.

This is also where DOP's **immutability/data contracts** meet DOD's **performance layouts**: optimization must never break identity, uniqueness, or cross-column consistency.

## 15. Benchmark Design: Microbenchmark vs. End-to-End

We should maintain **two measurement layers**, as they answer two different questions.

### 15.1. Kernel Microbenchmarks

Measure W1 and W2 individually to isolate layout impact on scanning/filtering/updating. Conditions:

- Same data and outputs.
- Clarify whether the working set fits in cache or exceeds LLC.
- Exclude build/conversion if **intentionally measuring only the kernel**.
- Verify checksums and post-update state.
- Measure across multiple sizes and active ratios.

Microbenchmarks answer: "Once data is already laid out, how fast does this kernel run?"

### 15.2. End-to-End Benchmarks

Measure the entire chain:

~~~text
Decode input
    |
    v
Validate + transform
    |
    v
Build/index/layout
    |
    v
Run workloads W1/W2/W3 at realistic weights
    |
    v
Serialize/export/persist
    |
    v
System response / output
~~~

End-to-end answers: "Given a real operating schedule and data lifecycle, which option meets targets better?"

For instance, a pipeline processing a 100,000-record batch and discarding it may lose due to layout conversion; a service holding millions of records in RAM for hours may gain substantially if the same kernel runs thousands of times.

### 15.3. Analyzing Latency and Throughput

**Latency** answers how long one unit of work takes. **Throughput** answers how many units finish per second. Increasing batch size can raise throughput while increasing wait latency for an individual request. Thus, if a system has a p95 SLA, never optimize solely for records/second.

Explicitly record:

- Units: ms/request, ns/element, records/s, bytes/s.
- Percentiles: median, p95, p99 when meaningful with enough samples.
- Thread count, concurrency, and resource limits.
- Data scale; cache hit/miss rates if measurable.
- Correct outputs and actual records processed.

## 16. Controlling Noise and Measurement Bias

### 16.1. Warm-Up, JIT, and Compilers

Before measuring, distinguish:

- **Ahead-of-time compiled (C++/Rust/Go):** compiler flags and versions shape machine code; CPUs have turbo/throttling.
- **JIT-compiled (JavaScript/Java/.NET):** early iterations include compilation, tiering, and deoptimization.
- **Database/I/O systems:** connection pools, page caches, network, and lock contention also shift over time.

Never mix cold-start and steady-state runs into one number without stating the purpose.

### 16.2. Execution Order Can Introduce Bias

Running AoS 100 times followed by SoA 100 times can experience different conditions as CPU temperature rises, clock speeds shift, or caches retain prior test data. Therefore:

- Randomize or alternate A/B order across rounds.
- Run multiple independent rounds.
- Monitor thermals/clocks and background load if needed.
- Report medians and distributions rather than picking only the fastest run.

### 16.3. Data Must Have a Representative Distribution

Do not use all `active=1` if real apps have many inactive items. Do not use sequential IDs for benchmarks meant to test random lookups. Do not test only cache-resident datasets if production holds gigabytes.

Use fixed seeds when generating random data for reproducibility, while also testing multiple seeds to avoid lucky patterns. Distinguish data **shuffled before timing** from random number generation inside the timed region; when benchmarking lookups, do not include RNG cost unless production actually generates random lookups live.

### 16.4. Prevent the Benchmark from Being Eliminated

Compilers can eliminate loops if results go unused. The C++ example prints checksums and validates state before timing; production harnesses should use proper compiler/framework sinks/black-boxes and confirm outputs genuinely depend on computed data.

A benchmark that "does nothing useful" may measure very fast yet mean nothing at all.

## 17. Multithreaded Measurements: False Sharing, NUMA, and Memory Saturation

Adding threads can reorder layout rankings:

- In SoA, two threads writing adjacent elements on the same cache line can cause **false sharing** if work partitioning makes cores bounce lines continuously.
- In AoS, two threads writing different fields of the same or adjacent entities can likewise contend on cache lines.
- Partitioning data by chunks where each thread owns a separate region can improve locality and coherence.
- On NUMA systems, threads accessing memory on another socket/node incur different latency and bandwidth.
- On large streaming workloads, DRAM bandwidth can saturate before all CPU cores are utilized.

### 17.1. Modes to Compare

| Mode | Goal |
|---|---|
| Single thread, warm cache | Establish baseline overhead and kernel throughput |
| Single thread, exceeding LLC | Observe DRAM bandwidth/latency impact |
| Multithreaded, contiguous partitions | Evaluate locality and scaling |
| Multithreaded, overlapping access regions | Evaluate contention and coherence traffic |
| Multi-socket / NUMA nodes | Evaluate local/remote access and memory placement |

Changing thread count is an independent variable; never compare single-threaded AoS against 8-threaded SoA and conclude the layout sped things up 8×. You may compare **best achievable end-to-end** separately, provided resources used are explicitly disclosed.

## 18. Results Table and Interpretation

Record actual results in structured tables rather than quoting a single speedup number:

| Metric | AoS | SoA | AoSoA B=8 | Notes |
|---|---|---|---|---|
| Payload data (MB) | Fill after run | Fill after run | Fill after run | Include padding/capacity per target |
| Peak memory (MB) | Fill after run | Fill after run | Fill after run | Include conversion/index |
| W1 median (ms) | Fill after run | Fill after run | Fill after run | Same N and active ratio |
| W2 median (ms) | Fill after run | Fill after run | Fill after run | Reset snapshot before each pass |
| W3 p95 (ms) | Fill after run | Fill after run | Fill after run | Same ID set and index scope |
| Build/conversion (ms) | Fill after run | Fill after run | Fill after run | Report standalone and end-to-end |
| Full workflow throughput | Fill after run | Fill after run | Fill after run | Declared workload weights |
| Correctness | PASS/FAIL | PASS/FAIL | PASS/FAIL | Mandatory before ranking |

**No measurements are pre-filled**, because this lesson does not run benchmarks on a specific machine. When real data is collected, attach hardware config, compiler, dataset, seed, repetitions, and measurement methodology.

### 18.1. Compute Speedup in the Right Direction

When the metric is **time**, speedup of B over A is:

\[
\mathrm{Speedup}_{B/A} = \frac{T_A}{T_B}
\]

Purely mathematical example: A takes 12 ms and B takes 8 ms, so B is `12/8 = 1.5`× faster; time dropped by roughly `33.3%`. These numbers do not represent AoS/SoA measurements.

When the metric is **throughput**, invert the ratio relative to time:

\[
\mathrm{Throughput\ ratio}_{B/A}
= \frac{Q_B}{Q_A}
\]

Never say "50% faster" without specifying whether that means 50% higher throughput or 50% lower latency; the two interpretations yield different factors.

### 18.2. Reading Differences Between Micro and End-to-End

Suppose SoA wins W1 yet loses W3 and spends high conversion time. Do not conclude "SoA loses completely." You might:

- Use SoA only for an **analytics snapshot**, keeping AoS for individual lookup interfaces.
- Add an index or lookup cache with clear synchronization rules.
- Keep hot fields columnar and remaining fields row-oriented.
- Increase snapshot reuse before export.

Likewise, if AoS wins W2, that does not mean every system should abandon SoA. Decisions depend on **workload weights** and non-CPU constraints such as memory, complexity, and correctness.

## 19. Multi-Objective Decision-Making Instead of One-Dimensional Ranking

Suppose there are four criteria:

1. **p95 latency** of the API must stay below the committed threshold.
2. **Peak memory** must stay within machine limits.
3. **Batch throughput** must meet processing schedules.
4. **Development/maintenance cost** must fit team capacity.

The fastest option on W1 might blow the memory budget or degrade W3 p95. This is a **multi-objective** problem.

### 19.1. Hard Constraints First

Before comparing performance scores, eliminate options that:

- Violate business contracts or produce wrong results.
- Exceed memory, record-count, or structure limits.
- Fail concurrency, consistency, or authorization requirements.
- Breach mandatory latency thresholds on critical workloads.

Only then compare **valid** candidates on performance and cost.

### 19.2. Pareto Frontier

An option is **dominated** if another option is no worse on every important criterion and strictly better on at least one. Non-dominated options form a Pareto frontier of candidates; the final pick still reflects product priorities.

You do not need to collapse every criterion into an arbitrary "composite score." Write plainly: "SoA wins batch throughput, AoS wins memory and lookup latency, hybrid layout meets both SLAs at moderate implementation cost."

**Engineering cost is a real cost:** extra indexes, replicas, and conversion flows complicate debugging and error handling. Treat it as an explicit criterion, not an excuse to ignore performance.

## 20. Project Application Process

**Step 1 — Capture a baseline.** Measure latency, throughput, memory, and correctness of the current design. Never change code before knowing the bottleneck.

**Step 2 — Gather workload data.** Record query types, active ratios, data sizes, read/write mix, snapshot retention duration, and conversion/export frequencies.

**Step 3 — Lock down data contracts.** Required fields, ID stability, null and ordering semantics, and invariants needed under concurrent updates.

**Step 4 — Propose minimal layouts.** E.g., baseline AoS, SoA, hot-cold split; add complex AoSoA/ECS/indexes only for concrete hypotheses.

**Step 5 — Write equivalent transformations.** Each variant uses identical data, workload, and outputs; write tests comparing outputs and state.

**Step 6 — Measure parts separately.** Build/conversion, W1/W2/W3, export, and end-to-end. Record memory and cache/CPU counters when possible.

**Step 7 — Expand test ranges.** Small/large N, varying active ratios, random access, hot keys, concurrency, missing data, and updates/sorts.

**Step 8 — Weigh constraints and trade-offs.** Reject incorrect/SLA-failing options; compare Pareto frontier across latency, throughput, memory, and maintenance.

**Step 9 — Roll out with safeguards.** Keep regression tests, reproducible benchmarks, post-rollout production monitoring, and a rollback plan if p95 or memory degrades.

## 21. Common Mistakes When Comparing Layouts

| Mistake | Wrong Conclusion That Can Result | Fix |
|---|---|---|
| Comparing AoS with many fields against SoA with only a few | "SoA saves more" merely from dropping data | Enforce identical schemas or declare projections |
| Variant A scans all items, B processes pre-filtered items | "B is faster" because it does less work | Keep identical result sets and include selection cost |
| W2 fails to reset snapshots between trials | Each trial runs on mutated state | Reset from baseline outside timed region or redesign loop |
| Measuring only kernel, omitting conversion/export | Ignores cost dominating most requests | Measure micro and end-to-end separately |
| Testing small cache-fitting N and extrapolating to GBs | Misses DRAM/cache misses | Test multiple working set sizes |
| Benchmarking sequential IDs instead of random lookups | Overestimates locality | Use representative query distributions |
| Comparing different compiler flags/threads silently | Wrongly credits layout for gains | Fix environment or disclose full-system comparison |
| Taking only the fastest run | Hides noise and bad p95 tails | Repeat, report medians/percentiles and dispersion |
| Omitting checksums/output checks | Compiler optimizes away work | Ensure outputs are observed and verified |
| Omitting metadata/index memory | Underestimates footprint | Measure peak memory and auxiliary structures |
| Changing float addition order yet demanding bit-identical | False failures from rounding | Set justified tolerances |
| Assuming SoA always triggers SIMD | Overclaiming speed | Inspect vectorization reports and machine code |
| Measuring only reads, omitting add/delete/compact | Picks layout with costly updates | Measure full data lifecycle |
| Picking one metric winner despite SLA breach | "Fastest" option unusable in practice | Apply hard constraints first |
| Ignoring NUMA/false sharing | Scaling shifts when adding threads | Measure across thread counts and ownership schemes |
| Optimizing from another machine's numbers | Production performance fails to improve | Measure on target hardware/workloads |

## 22. Practice Exercises

### Exercise A — Lock Workload Before Measuring

Given a system managing 2 million students with operations: compute class averages, edit one student's grade, look up by ID, and export JSON. Build a weight and access-distribution table per operation. State three hypotheses about AoS, SoA, and hybrid layouts.

**Pass criteria:** targets defined by real operations rather than guessed from structure names; every hypothesis lists metrics to measure.

### Exercise B — Two Equivalent C++ Kernels

Using the W1/W2 example, vary active ratio to 1%, 50%, and 99%. Run with N smaller than cache and N larger than LLC. Verify checksums and post-step state before recording timing tables.

**Pass criteria:** both layouts agree within stated tolerance; never report numbers without N, active ratio, and environment details.

### Exercise C — Computing Break-Even Threshold

A new approach requires 30 ms conversion, cuts each kernel pass from 1.2 ms to 0.8 ms, and leaves export unchanged. Compute how many kernel reuses repay conversion, and explain why source update frequency can shift this threshold.

**Check hint:** each pass saves 0.4 ms; 30 / 0.4 = 75. Looking solely at time, more than 75 passes make total time lower; exactly 75 passes breaks even.

### Exercise D — Lookups by ID

Generate 100,000 IDs with both dense and sparse distributions, building the same `ID -> position` mapping for AoS/SoA. Measure index build, lookup, and payload gather separately; test 0%, 10%, and 50% missing IDs.

**Pass criteria:** never compare direct position access against hashed ID lookup; state index memory and hit/miss rates.

### Exercise E — AoSoA and SIMD

Build AoSoA layouts with B = 4, 8, 16, 32. Test with row counts not divisible by B. Compare W1/W2 against AoS and SoA, inspect vectorization reports, and measure with/without SIMD optimization if tooling allows.

**Pass criteria:** never treat padding elements as valid entities, never alter formulas; base conclusions on measurements.

### Exercise F — Making a Multi-Objective Decision

Suppose you have three **measured** options with p95 latency, throughput, and peak memory. Set SLAs: p95 under 40 ms, memory under 2 GiB. Eliminate violating options, identify non-dominated candidates, and write a decision paragraph justifying both performance and maintenance.

**Pass criteria:** never pick the highest-throughput option if it violates SLAs; state how criteria are prioritized.

## 23. Self-Assessment Checklist

- [ ] Workload is described by operations, frequencies, distributions, sizes, and outputs.
- [ ] AoS, SoA, AoSoA, or hybrid represent the exact same logical data.
- [ ] All candidates share identical filtering, update rules, and error policies.
- [ ] Correctness is verified prior to measuring performance.
- [ ] For write operations, every trial starts from the same snapshot.
- [ ] Kernel, build/conversion, indexing, and export are measured separately when needed.
- [ ] End-to-end measurements reflect real lifecycles and workload weights.
- [ ] Multiple working set sizes (cache vs. DRAM) and selectivities have been tested.
- [ ] Direct lookup, indexed lookup, and payload gather are distinguished.
- [ ] Compiler flags, runtime, CPU, thread count, and benchmark config are reported.
- [ ] Warm-up, repeated trials, medians/percentiles, checksums, and dead-code prevention are used.
- [ ] Memory measurements cover payload, padding, metadata, indexes, spare capacity, and temp allocations.
- [ ] AoSoA/ECS/SIMD are evaluated on real paths rather than theoretical expectations.
- [ ] When multithreaded, bandwidth saturation, false sharing, and NUMA are considered.
- [ ] Final choice satisfies correctness, SLAs, and budgets before performance ranking.
- [ ] Results and reproduction steps suffice for others to verify.

## Conclusion

To compare memory layouts, start from **the same workload and the same output contract**, not from slogans like "SoA is faster than AoS" or "ECS is always optimal." AoS, SoA, AoSoA, hybrid layouts, and indexes create distinct trade-offs across cache, access latency, bandwidth, SIMD, footprint, and update cost.

A meaningful measurement requires **the right data, right task, right environment, and right units**. Microbenchmarks diagnose kernel behavior; end-to-end benchmarks decide whether an option pays off once conversion, indexing, serialization, and state lifecycle are included. Verify correctness first, measure across workload ranges, and pick a design that satisfies product constraints at reasonable total cost.
