# Array of Structures of Arrays: Combining Small Groups with Columnar Layout

**Array of Structures of Arrays (AoSoA)** is a **memory layout** sitting between two familiar styles: *Array of Structures* (AoS, array of records) and *Structure of Arrays* (SoA, per-field arrays). AoSoA splits a dataset into **small blocks** (*block*, *tile*, or *chunk*); inside each block, values of each field sit in a contiguous array. The blocks themselves are stored as a sequence.

This technique appears in particle processing, simulations, graphics, ECS (*Entity Component System*) architectures, and repetitive loops over large data volumes. In **Data Oriented Programming (DOP)**, AoSoA embodies the idea: contracts describe *what the data means* while physical representation is chosen by *how the data is actually processed*. It can create favorable conditions for memory locality, batch processing, and SIMD, without automatically guaranteeing faster execution than AoS or SoA.

> **Core point:** AoSoA = **array of blocks**, each block is **a structure containing per-field arrays**. Block size is a design parameter that must be measured; elements at the same *lane* inside a block must belong to the same logical record.

## 1. Reviewing AoS and SoA with One Model

Suppose a program simulates many particles moving in 2D. Each particle has coordinates `(x, y)`, velocities `(vx, vy)`, and an `active` flag indicating whether the particle needs updating.

### AoS: A Particle's Fields in One Record

```cpp
struct Particle {
    float x, y;
    float vx, vy;
    bool active;
};

std::vector<Particle> particles;
```

Conceptual view in memory:

```text
AoS (each bracket is one record)

[x0 y0 vx0 vy0 active0] [x1 y1 vx1 vy1 active1] [x2 y2 vx2 vy2 active2] ...
```

**Strengths:** readable, easy to manage a single particle, convenient when a task needs most fields of a record. **Limits:** if only summing `x` across many particles, the CPU may have to step past `y`, `vx`, `vy`, `active` or jump by a large stride between useful `x` values. In C/C++, `std::vector<Particle>` stores `Particle` elements contiguously, yet **the `struct` size may include alignment padding**.

### SoA: All Values of the Same Field in One Sequence

```cpp
struct ParticlesSoA {
    std::vector<float> x, y, vx, vy;
    std::vector<std::uint8_t> active;
};
```

```text
SoA (each line is one field)

x:       [x0       x1       x2       x3       ...]
y:       [y0       y1       y2       y3       ...]
vx:      [vx0      vx1      vx2      vx3      ...]
vy:      [vy0      vy1      vy2      vy3      ...]
active:  [active0  active1  active2  active3  ...]
```

**Strengths:** easy to scan one or a few columns contiguously, convenient for vector operations on uniform numeric data. **Limits:** must keep all columns index-aligned, synchronized on add/delete, and potentially read multiple separate regions when processing a full particle. SoA is not always faster: the decision depends on how many fields are accessed and how they are processed.

## 2. How Does AoSoA Sit Between Both Layouts?

Choose block size **B = 4** for illustration. Each block holds up to four particles, yet inside the block values are grouped **by field**:

```text
AoSoA, B = 4

Block 0 (particles 0, 1, 2, 3)
┌───────────────────────────────────────────────────────┐
│ x:       [x0       x1       x2       x3      ]        │
│ y:       [y0       y1       y2       y3      ]        │
│ vx:      [vx0      vx1      vx2      vx3     ]        │
│ vy:      [vy0      vy1      vy2      vy3     ]        │
│ active:  [a0       a1       a2       a3      ]        │
└───────────────────────────────────────────────────────┘

Block 1 (particles 4, 5, 6, 7)
┌───────────────────────────────────────────────────────┐
│ x:       [x4       x5       x6       x7      ]        │
│ y:       [y4       y5       y6       y7      ]        │
│ vx:      [vx4      vx5      vx6      vx7     ]        │
│ vy:      [vy4      vy5      vy6      vy7     ]        │
│ active:  [a4       a5       a6       a7      ]        │
└───────────────────────────────────────────────────────┘

Block 2 (particles 8, 9; last two lanes unused)
┌───────────────────────────────────────────────────────┐
│ x:       [x8       x9       --       --      ]        │
│ y:       [y8       y9       --       --      ]        │
│ vx:      [vx8      vx9      --       --      ]        │
│ vy:      [vy8      vy9      --       --      ]        │
│ active:  [a8       a9       --       --      ]        │
└───────────────────────────────────────────────────────┘
```

Each column is actually **a small array inside the block**; not five huge global arrays as in SoA. Blocks can lie contiguously in `std::vector<Block>` or be managed by a dedicated allocator.

With logical element index `i` and block size `B`, coordinates inside AoSoA are:

\[
\text{block}(i)=\left\lfloor\frac{i}{B}\right\rfloor,
\qquad
\text{lane}(i)=i\bmod B.
\]

For example with `B = 4`: particle 0 is `(block 0, lane 0)`; particle 3 is `(0, 3)`; particle 4 is `(1, 0)`; particle 9 is `(2, 1)`. Looking up a field, such as `x` of particle `i`, conceptually takes the form `blocks[i / B].x[i % B]`.

**Two invariants must hold:** fields at the same `(block, lane)` belong to the same particle; only lanes marked as **used** may be processed. Never sort the `x` array alone without sorting the remaining arrays accordingly.

## 3. Why Is It Called "Array of Structures of Arrays"?

Reading the name from outside in:

1. **Array:** there is a sequence of **blocks**.
2. **Structures:** each element in the sequence is a `Block` struct.
3. **of Arrays:** inside `Block` are the arrays `x[B]`, `y[B]`, `vx[B]`, `vy[B]`, `active[B]`.

As a result, each computation can focus on uniform lanes inside one block, then iterate to the next block. When full access to one particle is needed, all its fields live in the same block, though not adjacent as in an AoS record.

Consider two extremes to build intuition: if `B = 1`, each block holds just one element per field, behaving close to AoS with extra block metadata. If `B` is very large and approaches the total element count, one block holds long arrays, approaching SoA. That is a **layout comparison**, not implying identical overhead, APIs, or performance guarantees.

## 4. Simple AoSoA Implementation in C++17

The following code illustrates a particle container with block size given as a template parameter. It uses `std::array` for each field, `std::vector` for the block sequence, and `used` to avoid reading unpopulated lanes. It compiles with a C++17 compiler.

```cpp
#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

struct Particle {
    float x, y, vx, vy;
    bool active;
};

template <std::size_t B>
class ParticleAoSoA {
    static_assert(B > 0, "Block width must be positive");

    struct Block {
        std::array<float, B> x{};
        std::array<float, B> y{};
        std::array<float, B> vx{};
        std::array<float, B> vy{};
        std::array<std::uint8_t, B> active{};
        std::size_t used = 0;
    };

    std::vector<Block> blocks_;
    std::size_t count_ = 0;

public:
    void push_back(const Particle& p) {
        if (blocks_.empty() || blocks_.back().used == B) {
            blocks_.emplace_back();
        }

        Block& block = blocks_.back();
        const std::size_t lane = block.used++;

        block.x[lane] = p.x;
        block.y[lane] = p.y;
        block.vx[lane] = p.vx;
        block.vy[lane] = p.vy;
        block.active[lane] = p.active ? 1 : 0;
        ++count_;
    }

    // Update in place in the buffer owned by the container.
    void integrate(float dt) {
        for (Block& block : blocks_) {
            for (std::size_t lane = 0; lane < block.used; ++lane) {
                if (block.active[lane] == 0) continue;
                block.x[lane] += block.vx[lane] * dt;
                block.y[lane] += block.vy[lane] * dt;
            }
        }
    }

    Particle at(std::size_t i) const {
        if (i >= count_) throw std::out_of_range("Particle index");
        const Block& block = blocks_[i / B];
        const std::size_t lane = i % B;
        return Particle{
            block.x[lane], block.y[lane],
            block.vx[lane], block.vy[lane],
            block.active[lane] != 0
        };
    }

    std::size_t size() const noexcept { return count_; }
    static constexpr std::size_t blockBytes() { return sizeof(Block); }
};

int main() {
    ParticleAoSoA<8> particles;
    particles.push_back(Particle{0.0f, 0.0f, 2.0f, 4.0f, true});
    particles.push_back(Particle{5.0f, 6.0f, 1.0f, 1.0f, false});

    particles.integrate(0.5f);

    const Particle a = particles.at(0);
    const Particle b = particles.at(1);
    std::cout << a.x << ", " << a.y << "\n"; // 1, 2
    std::cout << b.x << ", " << b.y << "\n"; // 5, 6: inactive
}
```

In the example, **`integrate` mutates data in place**, so it is **not a pure function**. That does not conflict with DOP: on high-performance paths, mutating **a buffer with explicit ownership** avoids copy costs; when pure computation is needed, construct a new snapshot and keep the input unchanged. The vital distinction is avoiding **hidden** side effects on data held simultaneously by uncontrolled components.

`dt` is passed explicitly rather than reading a clock itself. The application contract must check that `dt` is finite and non-negative (if advancing forward only) and ensure coordinates stay within allowed bounds; this container is intentionally kept small to clarify the layout. Untrusted input data still needs validation before loading.

### Why Track `used`?

Suppose there are 10 particles and `B = 8`. The first block holds 8 particles; the last block holds only 2. Both blocks **allocate room for 8 lanes**, yet the loop on the last block must only process `lane = 0` and `lane = 1`. Iterating unconditionally all eight times could process lanes without logical elements, corrupting statistics or generating meaningless data.

In vectorized kernels, a **valid-lane mask** can be used for tail lanes instead of looping to `used`, though partial blocks and each particle's `active` mask must still be handled properly. `active = false` and "unused lane" are **two different meanings**.

## 5. Running Processing Block by Block

In a particle simulation, each time step updates `x` and `y` from `vx`, `vy`. With AoSoA, the processor can take one block and scan sequences with the same lane count:

```text
For each block:
    n = number of used lanes
    For lane from 0 to n - 1:
        If active[lane] = 1:
            x[lane] = x[lane] + vx[lane] * dt
            y[lane] = y[lane] + vy[lane] * dt
```

Potential gains come from processing many uniform elements consecutively, reducing back-and-forth switches across unneeded fields. A block can be small enough that multiple simultaneously accessed columns stay in a suitable cache level, yet large enough to give the CPU vectorization opportunities. This condition depends heavily on specific hardware and instruction sequences.

**SIMD (*Single Instruction, Multiple Data*)** lets one instruction operate on multiple elements of the same data type. For instance, eight 32-bit `float`s total 32 bytes, matching the width of a 256-bit vector register; however, that **does not mean `B = 8` is guaranteed fastest or that the compiler automatically emits SIMD instructions**. Other factors include CPU instruction set, alignment, branching on `active`, operation ordering, compiler vectorization capability, load/store cost, and dataset size.

With randomly distributed `active` flags, a per-lane `if` can hinder vectorization. One option is processing with **SIMD masks** or partitioning active particles into a separate group; the latter incurs group-building and update costs. Measure on real data distributions before deciding.

## 6. Complexity Analysis and Memory Cost

Suppose there are `n` logical elements, each block holding at most `B` elements. The number of blocks to allocate is:

\[
N_{\text{blocks}}=\left\lceil\frac{n}{B}\right\rceil.
\]

If a logical record has `F` fields and the `j`-th field has physical size `s_j` bytes, the **raw payload of the data arrays inside the blocks**, excluding headers, metadata, and alignment, is approximately:

\[
M_{\text{columns}} =
N_{\text{blocks}}\times B\times\sum_{j=1}^{F}s_j.
\]

The number of unused lanes due to an underfilled last block is `N_blocks × B − n`; payload spent on empty lanes is:

\[
M_{\text{unused lanes}} =
(N_{\text{blocks}}B-n)\sum_{j=1}^{F}s_j.
\]

For example with **10 particles, B = 4**, each particle needing four 4-byte `float` fields and a 1-byte `active` code: logical payload = `10 × (4×4 + 1) = 170` bytes. AoSoA allocates 3 blocks × 4 lanes = 12 lanes, or `12 × 17 = 204` bytes of array payload; **34 bytes** belong to two unused lanes. That figure *excludes* per-block `used`, alignment padding, `std::vector` overhead, or spare capacity.

In real C++, `sizeof(Block)` can exceed the sum of array sizes due to metadata and padding. Especially if `alignas(32)` or `alignas(64)` is applied to blocks, object size can grow to preserve alignment. You can observe it via `ParticleAoSoA<8>::blockBytes()` in the build environment, yet **never treat a single platform's `sizeof` as universal for all CPUs/ABIs**.

| Task | AoS | SoA | AoSoA |
|---|---|---|---|
| Traverse all n particles | O(n) | O(n) | O(n) |
| Access particle by valid index | O(1) | O(1) | O(1), compute `block` and `lane` |
| Append a particle with capacity available | Usually amortized O(1) | Usually amortized O(1) across columns | Usually amortized O(1); may allocate new block |
| Delete middle particle **preserving order** | Potentially O(n) due to shifting | Potentially O(n) across all columns | Potentially O(n), depending on strategy and block/lane moves |
| Memory for n particles | O(n) | O(n) | O(n), plus tail lane padding and per-block metadata |

All options remain O(n) time when updating all `n` particles. AoSoA mainly affects **constant factors, bytes read/written, and CPU-level execution**, rather than turning O(n) asymptotic complexity into O(1).

## 7. Choosing Block Size B: No Single Optimal Number for Every Case

Block size is a crucial factor. A smaller block can:

- Reduce the volume of data carried when processing a small group and improve work-scheduling flexibility.
- Increase the **number of blocks**, metadata, and loop-control overhead.
- Limit consecutive elements per array, potentially making vectorization harder to exploit.

A larger block can:

- Yield longer column runs favorable for some SIMD loops and sequential accesses.
- Reduce per-element metadata at larger scales.
- Increase the data footprint per block, risk exceeding cache, and enlarge wasted space in the last block or partially filled blocks.

**Do not default `B` to SIMD lane count.** Vector register width is only one input. For instance, if a computation needs four numeric columns at once, `B = 32` is `4 × 32 × 4 = 512` bytes of numeric payload per block, excluding active flags and metadata. How columns are read, cache hierarchy, loop structure, and the specific CPU all govern the choice. Candidate values like `B = 4, 8, 16, 32, 64` are only **candidates to benchmark**, not a universal configuration table.

### Alignment and Address Arithmetic

When `B` is a power of two, integer division and modulo by `B` can often optimize into bit shifts and masks when the compiler knows `B` at compile time. Still, do not hand-optimize tiny arithmetic before proving it is a bottleneck. Aligning small arrays to favorable boundaries for vector loads/stores must also be verified with `alignof`/`sizeof` and actual machine code; careless use of `alignas` can inflate padding.

## 8. Comparing AoS, SoA, and AoSoA by Access Pattern

| Processing Need | AoS | SoA | AoSoA |
|---|---|---|---|
| Operations mainly on **one full record** | Usually natural, minimal mapping | Must read multiple columns | Reads multiple columns within the same block |
| Scanning **one field** across all elements | Stride equal to record size | Fits contiguous sequences very well | Short contiguous runs within each block |
| Updating **multiple fields** per particle | Good if related data sits close | Columns are separate | Needed columns grouped per tile |
| SIMD on uniform numeric data | May need conversion/gather depending on layout | Often has layout advantage | Can vectorize block by block |
| Frequent element add/remove | Simpler structure | Must maintain all columns | Must manage blocks, lanes, and synchronized data |
| Sparse fields or optional components | Can contain many empty slots | Can use sparse arrays/sparse sets | Needs tile strategy and occupancy management |
| Understandability and maintenance | High for small domain models | Must uphold index invariants | Multiple index layers, metadata, and update rules |

This is a **qualitative comparison**, not a performance guarantee. For example, if the main job only reads field `x` across the entire dataset, SoA with one contiguous `x` array can be simpler and faster than AoSoA by avoiding multi-block stepping. Conversely, if a kernel needs a small set of fields per tile, AoSoA can strike a good balance. If the primary workload looks up particles by identifier, all three may need a **separate index** to avoid O(n) scans.

## 9. Deletion, Sorting, and Preserving Relationships Between Columns

The illustrative implementation above only **appends** and **reads/updates** to keep the `i → (i/B, i%B)` mapping simple. In real systems, deleting particles takes three common paths:

1. **Shift elements to preserve order:** every column in every affected block must shift together; O(n) worst case and can move lots of memory.
2. **Swap-and-pop:** copy **all fields of the last element** into the deleted slot and decrement element count; can save time when stable order is not required. The moved particle's logical index changes, so an `entity ID → slot` index must also update.
3. **Tombstone/free-list:** mark lanes unused and reuse later; avoids shifting data, but leaves **holes inside blocks**, requiring bitmaps/valid masks and periodic compaction.

With tombstones, the assumption "every block except the last is full" no longer holds, and plain `i/B` indexing **no longer represents the i-th logical element**. You must distinguish stable IDs, physical slots, and logical order. To keep the lesson simple, the C++ example above omits deletion; adding deletion without revising the access contract easily introduces subtle bugs.

**Sorting** is similar: never sort the `x` array alone while forgetting `y`, `vx`, `vy`, `active`. To sort by position, swap every field of each particle or rebuild the block sequence in the new order. Another option is maintaining a sorted index array, trading extra memory and an indirection step.

## 10. Connecting AoSoA to ECS and Batch Processing

In **ECS**, entity data lives in **components** while **systems** process matching component sets. Some ECS architectures use **archetypes/chunks** to group entities with identical component sets; inside a chunk, data can be organized column-wise or in a layout close to AoSoA.

However, **ECS is not synonymous with AoSoA**: ECS is an architectural way of organizing data and behavior; AoSoA is a **physical memory layout choice**. Some ECS implementations store close to SoA or sparse sets; some simulations use AoSoA without using ECS at all. Equating the two leads to unnecessary architectural decisions.

A movement system can take blocks holding `position` and `velocity`; a collision system may need other fields. Splitting work by block helps distribute work across threads and process in batches; yet data ownership must be defined so two threads never write the same element simultaneously.

**Concurrency note:** assigning distinct blocks is usually cleaner than splitting individual particles, yet does not automatically prevent *false sharing*. Two threads may write different regions that still share a cache line, causing cache-line bouncing across cores. Block alignment or padding can mitigate some cases at the cost of extra padding; measurement remains the final arbiter.

If blocks are processed on a GPU, block size must also consider GPU memory coalescing and thread-group sizes; CPU optimization rules do not automatically transfer to GPUs. In both environments, keeping **logical data contracts** independent of layout lets you swap execution backends without changing particle semantics or API results.

## 11. Measuring AoSoA Performance Fairly

To know if AoSoA is worth using, benchmark the real task and count all costs. A practical process:

1. **Lock down the problem:** e.g., update positions of `n` particles for 1,000 time steps at a defined `active` ratio; or sum `x` and `y` across one million elements.
2. **Keep contracts identical:** AoS, SoA, and AoSoA use the same particle count, initial values, numeric types, update rules, and produce equivalent results within specified floating-point tolerances.
3. **Use the same environment:** record CPU, compiler version, optimization flags, OS, thread count, and background load. In C++, test a Release build with appropriate optimization flags.
4. **Separate build/conversion and processing costs:** measure AoS→AoSoA conversion, add/remove, API decoding separately, then measure the hot loop; if production converts on every request, include that cost in end-to-end latency.
5. **Try multiple B values:** e.g., `4, 8, 16, 32, 64`, measuring the same data rather than picking solely by CPU SIMD lane count.
6. **Inspect compiler and hardware:** if suspecting vectorization, check vectorization reports, assembly, or performance counters where available. Do not infer from a structure merely "looking contiguous."
7. **Track memory:** `sizeof(Block)`, actual block count, `std::vector::capacity()`, peak memory, allocation counts, cache misses, and GC time in managed runtimes.
8. **Repeat multiple times:** separate warm-up runs from steady-state runs, report medians and dispersion, and control optimizer effects and background noise.

In C++ benchmarks, the compiler may eliminate computations entirely if results are unobserved; use a benchmark library or a sink/consumer step so you do not measure an eliminated loop. Likewise, do not insert correctness assertions into the hot loop of only one variant, which makes comparison unfair.

| Variant | Build/Convert Time | Update Time for n Particles | Peak Memory | Correctness | Notes |
|---|---|---|---|---|---|
| AoS | Measure | Measure | Measure | Verify | Easy per-record manipulation |
| SoA | Measure | Measure | Measure | Verify | Globally contiguous columns |
| AoSoA, B = 8 | Measure | Measure | Measure | Verify | Small blocks, more blocks |
| AoSoA, B = 32 | Measure | Measure | Measure | Verify | Longer columns inside each block |
| AoSoA, B = 64 | Measure | Measure | Measure | Verify | Must check working set size |

The table intentionally **avoids fabricated numbers**. If you only process a few hundred particles or do many custom per-element operations, simple AoS may already be plenty. If scanning one column over very many particles, SoA may suit better. AoSoA is worth considering when **data blocks sized for kernels** are the dominant access unit and measurements prove a gain.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Processing all B lanes of the last block | Operating on lanes without logical elements | Track `used` or valid mask and process only valid lanes. |
| Sorting/deleting a single column | Particles' `x`, `y`, `vx`, `vy` get mismatched | Swap/move **all** fields as one particle unit. |
| Setting `B` to SIMD width and assuming speed | May increase padding or fail to vectorize | Test multiple `B` values, inspect assembly, and benchmark. |
| Overusing `alignas` | Inflates `sizeof(Block)` and wastes cache space | Measure actual layout and align only when beneficial. |
| Confusing physical slot with entity ID | Delete/swap causes indices to point to wrong entities | Use ID → slot mapping and update consistently. |
| Keeping long-lived references into `std::vector` blocks | Reallocation invalidates block pointers/references | Avoid holding references across insertions; `reserve` upfront or use address-stable design. |
| Letting multiple threads write the same block | Data races and undefined results | Assign ownership, synchronize, or use separate regions. |
| Measuring only the post-conversion loop | Ignores AoSoA construction, copying, and API output costs | Measure both kernel and end-to-end on real workloads. |

## 13. Applied Exercises

A simulation system has **10 particles**, each holding 32-bit `float`s `x`, `y`, `vx`, `vy` and a 1-byte `active` flag. The team tries AoSoA with `B = 4`.

1. How many blocks are there? Which block and lane hold particle 6 (0-indexed)? How many unused lanes remain in the last block?
2. Compute the logical payload and the payload allocated for the arrays inside the blocks, **excluding** metadata, alignment, and spare capacity.
3. If computing `x += vx × dt` with SIMD, why does `B = 4` not automatically guarantee SIMD execution and faster speed than SoA?
4. Add `countActive()` to `ParticleAoSoA<B>` so it does not count empty lanes in the last block. What changes if tombstones are allowed in every block?
5. If deleting particle 2 via swap-and-pop, which columns must update, and how must an `entityId → slot` table change?
6. With one million particles and 30% `active`, sketch a benchmark comparing AoS, SoA, AoSoA B = 8, and B = 32; what correctness checks, peak memory, and performance metrics should you measure?

**Key takeaway:** AoSoA combines **small groups (blocks/tiles)** with **columnar arrays inside each group**, giving designers control over processing units and balancing single-record access against multi-record scans. Its value lies in **actual access characteristics**, not its name or Big-O notation. Preserve block–lane mapping, handle partially filled blocks properly, govern data ownership, and measure caches, SIMD, memory, and conversion costs before adopting it.
