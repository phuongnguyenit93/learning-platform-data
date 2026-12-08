# Growth Factor and the Trade-off Between Copying and Spare Memory

A **dynamic array** allows appending elements at the end even when the total number of elements is not known upfront. To achieve this, it typically allocates a storage region with **a capacity larger than the current element count**. When the storage region fills up, the array must increase capacity, and increasing it may require allocating a new buffer and **moving or copying all existing elements**.

So how much should capacity grow each time? If it grows too little, the program repeatedly allocates and copies. If it grows too much, the program sets aside many unused memory slots. The **growth factor** is the parameter that balances these two kinds of cost.

This lesson belongs to the **Dynamic Arrays** chapter in the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure fundamentals through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; along with learning invariants, operations, and time and memory complexity to select suitable structures. Here, we use dynamic arrays to clearly see that an operation can be **very expensive in the worst case**, yet **cheap under amortized analysis**, and the price paid for speed can be spare memory.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `size`, `capacity`, and the amount of spare memory in a dynamic array.
2. Explain the rule for growing capacity by a factor `g > 1` and compare it with growing by a fixed amount.
3. Compute the number of reallocations, the number of elements to copy, and the number of empty slots after a sequence of `append` operations.
4. Prove why exponential capacity growth gives `append` **amortized `O(1)` time**.
5. Estimate spare memory right after growth and peak memory during storage relocation.
6. Choose `reserve`, growth/shrink strategies, and shrink thresholds suited to real workloads.

## 2. Three key quantities: size, capacity, and slack

In a dynamic array, separate clearly:

| Quantity | Meaning | Condition |
|---|---|---|
| **`size`** | Number of active elements currently in the array | `0 ≤ size ≤ capacity` |
| **`capacity`** | Number of positions that can be held before needing to grow | `capacity ≥ size` |
| **`slack = capacity - size`** | Number of positions currently reserved without holding elements | `slack ≥ 0` |

Example of an array with four values and eight positions:

```text
index:      0    1    2    3    4    5    6    7
          ┌────┬────┬────┬────┬────┬────┬────┬────┐
storage:  │ 12 │  7 │ 30 │  9 │    │    │    │    │
          └────┴────┴────┴────┴────┴────┴────┴────┘
            └── 4 elements ──┘ └── 4 spare slots ─┘

size = 4, capacity = 8, slack = 4
```

The key **invariants** are `0 ≤ size ≤ capacity` and all elements at positions `0, 1, …, size - 1` are valid per the structure's contract. The region from `size` to `capacity - 1` is reserved for future expansion; in C++ for instance, those positions **do not necessarily hold initialized objects**. Therefore they must not be accessed as existing elements.

When appending at the end:

- If `size < capacity`, write the new element at position `size` and increment `size`. No container reallocation is needed.
- If `size == capacity`, more space must be guaranteed. With a contiguous buffer, this process **may** include allocating a larger region, moving/copying `size` elements, freeing the old region, and then adding the new element.

**Note on the word "copying":** this lesson uses "copy/move" to refer to the work of transferring data to a new storage region. An implementation may **move** objects rather than making deep copies; cost and semantics depend on the element type, language, and library.

## 3. Capacity growth rule with factor g

A common strategy is choosing a factor `g > 1`; when full, the array grows capacity by:

\[
\boxed{C_{\mathrm{new}}=\max(C_{\mathrm{old}}+1,\lceil gC_{\mathrm{old}}\rceil)}.
\]

Where `C` is `capacity`, and `\lceil x\rceil` is ceiling rounding. The formula assumes `C_{\mathrm{old}} > 0`; when `capacity = 0`, an initial capacity (e.g., `1`) must be specified so it does not stay stuck at `0`.

| Factor `g` | When `capacity = 8`, new capacity | Intuitive characteristic |
|---|---:|---|
| `1.25` | `10` | Fewer new slots; may need to expand sooner |
| `1.5` | `12` | Intermediate spare level |
| `2` | `16` | More spare space right after expansion; usually fewer expansions |

With a multiplicative rule, capacity grows roughly **exponentially**: `C_0, gC_0, g^2C_0, …`, with rounding in implementations. Choosing a factor is a **design decision**, not an invariant property of the "dynamic array" type: different libraries, and even different versions of the same library, may use different policies.

### How does growing by a fixed amount differ?

Suppose we always add `k` slots instead of multiplying by a factor:

\[
C_{\mathrm{new}}=C_{\mathrm{old}}+k.
\]

Starting with capacity `k`, appending `n` elements requires roughly `n/k` expansions. Each expansion must copy a progressively longer array, making the total copied elements roughly:

\[
k+2k+3k+\cdots+\left(\frac nk-1\right)k
=\Theta\!\left(\frac{n^2}{k}\right)
\]

when `k` is a fixed constant and `n` is greater than `k`. Therefore, total time for `n` `append` calls can be `\Theta(n^2)`, i.e., an amortized cost of **`\Theta(n)` per call** when `k` is fixed.

Growing by a fixed amount limits spare slots at any instant at the cost of too many data transfers. To keep `append` amortized `O(1)` in the standard model, growing capacity **by a fixed ratio greater than 1** is the common approach.

## 4. Observing across ten appends

Suppose initially the array is empty with `capacity = 1`, each `append` adds one element, and it only expands when full. Using the exact rule `ceil(g × capacity)`:

| Factor | Capacities after each expansion | Expansion count | Total old elements copied/moved | Capacity after 10 appends | Spare slots |
|---|---|---:|---:|---:|---:|
| `g = 1.25` | `1 → 2 → 3 → 4 → 5 → 7 → 9 → 12` | `7` | `31` | `12` | `2` |
| `g = 1.5` | `1 → 2 → 3 → 5 → 8 → 12` | `5` | `19` | `12` | `2` |
| `g = 2` | `1 → 2 → 4 → 8 → 16` | `4` | `15` | `16` | `6` |

For `g = 2`, expansions occur before adding the `2`nd, `3`rd, `5`th, and `9`th elements respectively. Old elements moved total `1 + 2 + 4 + 8 = 15`. There are also **10 writes of new elements**, so counting single-element writes/moves gives `10 + 15 = 25` total.

For `g = 1.5`, elements moved total `1 + 2 + 3 + 5 + 8 = 19`. After 10 appends, the array has 2 spare slots, fewer than the 6 spare slots of `g = 2`.

**One must not conclude that `g = 2` always uses more memory at every point in time.** In this example, stopping right after 8 appends gives `capacity = 8` for `g = 2` and `capacity = 8` for `g = 1.5` as well. At some other sizes, an array with a smaller factor may have just crossed a new expansion and hold higher capacity than one with a larger factor. What can be analyzed are **trends, bounds, and cost distribution**, not merely a snapshot at one value of `n`.

## 5. Why does exponential growth have O(1) amortized cost?

One `append` when the array has free space takes `\Theta(1)` under the model where copying/writing one element has constant cost. Yet an `append` that triggers container expansion may have to move `n` elements and take `\Theta(n)`.

It can sound contradictory to say **`append` is amortized `O(1)`**. The difference lies in:

- **Worst case of a single operation:** can be `\Theta(n)`.
- **Amortized cost:** distributes the total cost of **a sequence of many operations** across each operation in the sequence.

### Total element-transfer cost forms a geometric series

First suppose without rounding, capacity grows exactly from `C` to `gC`. Over `r` expansions, the data transfers have sizes:

\[
C_0,\; gC_0,\; g^2C_0,\;\ldots,\;g^{r-1}C_0.
\]

Let `C_r = g^rC_0` be the final capacity. Total elements to move:

\[
\begin{aligned}
M_r
&=C_0+gC_0+\cdots+g^{r-1}C_0\\
&=C_0\frac{g^r-1}{g-1}\\
&=\frac{C_r-C_0}{g-1}.
\end{aligned}
\]

If there are `n` elements after the last growth, that growth only happened when near the previous capacity. Thus `C_r` is of the same order as `n` (specifically `C_r < gn` in a model starting with positive capacity and growing only when full). For **fixed** `g > 1`:

\[
\boxed{M(n)=O\!\left(\frac{g}{g-1}n\right)=O(n)}.
\]

Ceiling rounding can make growth steps not strictly equal to `g`, yet under the rule in Section 3, capacity levels still grow at least at rate `g`. Bounding backward from the final capacity, total copies remain bounded by a geometric series, so the `O(n)` result is unchanged.

We must still write `n` new elements, costing `O(n)`. Therefore:

\[
\underbrace{O(n)}_{\text{writing new elements}}
+\underbrace{O(n)}_{\text{moving old elements}}
=O(n)
\quad\Longrightarrow\quad
\boxed{\text{amortized }O(1)\text{ append}}.
\]

In the analysis above, `g` is treated as a **constant independent of `n`**. If `g` varies with `n` and approaches `1` very closely, constant factors and even the cost order can change. The result also assumes writing/moving one element has constant cost; for elements with expensive deep copies, that cost must be included.

### Practical meaning of the bound

The factor `\frac{g}{g-1}` in the upper bound for total moves increases sharply as `g` nears `1`:

| `g` | Approximate factor in upper bound `g/(g-1)` |
|---|---:|
| `1.125` | `9` |
| `1.25` | `5` |
| `1.5` | `3` |
| `2` | `2` |

This is **the factor of an upper bound**, not the guaranteed actual copy count for every `n`. For example, `g = 2` and `n = 10` has `15` moves, not literally `2n = 20`. Still, the table shows why factors close to `1` easily make copy costs substantial even though `Big-O` remains `O(n)` for the whole sequence.

## 6. Proving amortized cost by "saving up cost"

The result can be understood via the **accounting method**: each `append` is "charged" a fixed fee higher than that call's actual work. The surplus is saved to pay for rare expansions.

For example, with `g = 2`:

1. After capacity grows from `C` to `2C`, the array has about `C` free slots for further additions.
2. About `C` new appends must occur to fill the spare region before the next expansion.
3. The next expansion moves about `2C` old elements. Dividing that cost across the roughly `C` preceding appends, each only needs to contribute a **constant** number of cost units.

That is the intuition behind `amortized O(1)`. It **does not** mean the system literally collects currency or that every append takes identical time. Calls that trigger reallocation can still cause **latency spikes**.

Moreover, amortized **is not expected value**: the result here needs no assumption of random inputs or append timing following any probability distribution. It rests on the capacity rule and total work performed.

## 7. Spare memory: trading extra copies for reserved space

Right after the array fills at capacity `C` and one element is appended, the new capacity is roughly `gC`, while the new element count is `C+1`. The number of spare slots is:

\[
\mathrm{slack}\approx gC-(C+1)=(g-1)C-1.
\]

For large `C`, ignoring rounding effects and the single newly added element, the spare memory ratio **relative to capacity** right after expansion is nearly:

\[
\boxed{\frac{\mathrm{slack}}{\mathrm{capacity}}
\approx \frac{gC-C}{gC}=1-\frac1g}.
\]

If measuring spare slots **relative to existing elements**, the ratio is nearly:

\[
\boxed{\frac{\mathrm{slack}}{\mathrm{size}}\approx g-1}.
\]

These two ratios use **different denominators**, so which one is meant must be stated clearly when discussing memory.

| Factor `g` | Approx. spare / capacity right after growth | Approx. spare / size right after growth |
|---|---:|---:|
| `1.125` | `11.1%` | `12.5%` |
| `1.25` | `20%` | `25%` |
| `1.5` | `33.3%` | `50%` |
| `2` | `50%` | `100%` |

These ratios are **approximate limits right after expansion** for sufficiently large `C`, not a fixed waste fraction over the entire runtime. As subsequent `append` calls consume free slots, `slack` shrinks down toward 0. With a fixed growth factor, capacity remains of order `O(n)` in the number of existing elements, provided no excessively large capacity is explicitly kept.

**Byte estimate:** for a buffer directly storing fixed-size elements of `s` bytes, the container needs roughly `capacity × s` bytes (excluding metadata, alignment, or allocator overhead). Memory reserved without holding elements yet is `(capacity-size) × s` bytes. In languages where dynamic arrays store **pointers/references to objects**, such as a typical Python `list`, the spare portion consists mainly of reference slots rather than storage for entire objects themselves.

## 8. Peak memory when reallocation is required

Another easily overlooked cost is **peak memory** during expansion. Suppose the allocator cannot expand the old region in place and must:

1. Keep the old buffer of `C` slots intact to read data.
2. Allocate a new buffer of roughly `gC` slots.
3. Transfer the `C` elements to the new region, then free the old region.

While both buffers coexist, total allocated storage slots can be roughly:

\[
\boxed{C+gC=(1+g)C}.
\]

Considering only bytes storing fixed-size `s`-byte elements directly, peak memory from the **two buffers** can be near `(1+g)Cs`, plus metadata or temporary copy space. This is **the model for cases requiring region relocation**; an allocator might expand in place and not incur the same peak memory.

For example, with `C = 1{,}000{,}000` positions, 8 bytes each:

- If `g = 1.5`, old buffer is ~8 MB, new buffer ~12 MB; combined live buffers can be about **20 MB**.
- If `g = 2`, old buffer is ~8 MB, new buffer ~16 MB; total can be about **24 MB**.

The MB figures here use decimal `1 MB = 10^6` bytes and ignore auxiliary overhead. A program with a tight memory limit can fail during reallocation **even when the final buffer fits within budget**, because both old and new regions must be held temporarily.

### Element addresses can also change

If the array is moved to a new memory region, **pointers, references, or iterators pointing directly into the old region** may become invalid. This is a **correctness** consequence, not just performance. In C++ `std::vector`, reallocation invalidates iterators, pointers, and references to elements. After a capacity increase that may reallocate, do not continue using old addresses.

In Rust, the ownership/borrowing system prevents many kinds of reference usage across points where an array might relocate. In Python, code working with `list` via indices and object references has different semantics from holding a raw pointer to a slot in the list's buffer.

## 9. Simulating to measure factor impact

The following Python example simulates the **capacity policy**, without allocating and copying a real array. It counts old elements needing transfer on each expansion.

```python
from math import ceil


def simulate_appends(count, growth_factor):
    if count < 0 or growth_factor <= 1:
        raise ValueError("count must be >= 0 and growth_factor must be > 1")

    size = 0
    capacity = 1
    moved_elements = 0
    events = []

    for _ in range(count):
        if size == capacity:
            old_capacity = capacity
            capacity = max(size + 1, ceil(capacity * growth_factor))
            moved_elements += size
            events.append((size, old_capacity, capacity))

        size += 1

    return {
        "size": size,
        "capacity": capacity,
        "slack": capacity - size,
        "expansions": len(events),
        "moved_elements": moved_elements,
        "events": events,
    }


for g in (1.25, 1.5, 2.0):
    result = simulate_appends(10, g)
    print(g, result["capacity"], result["slack"],
          result["expansions"], result["moved_elements"])

# 1.25 12 2 7 31
# 1.5  12 2 5 19
# 2.0  16 6 4 15
```

In the simulation, each event `(size, old_capacity, new_capacity)` occurs only when `size == old_capacity`. Thus the elements to move in that event equal `size`. This rule is easy to verify by hand and matches the table in Section 4.

The snippet uses floating-point multiplication followed by `ceil`. When implementing allocation for very large data or untrusted sizes, **overflow and size-limit checks** should be performed before computing capacity/bytes to allocate; floating-point arithmetic can lose precision at very large sizes.

### Which metrics should be measured?

| Metric | How determined in simulation | Meaning |
|---|---|---|
| `expansions` | Count of full-array capacity-increase events | Indicates reallocation count |
| `moved_elements` | Sum of `size` before each growth | Element-transfer workload |
| `slack` | `capacity - size` at observation point | Spare memory |
| `capacity / size` | Ratio when `size > 0` | Provisioning ratio vs. useful data |
| `peak allocated slots` | Requires coexisting old/new region model | Risk of exceeding temporary memory limit |

The simulation above **does not measure** allocation time, cache latency, per-object move/copy cost, or fragmentation. Those require real benchmarks on the target language, library, and application data.

## 10. Choosing a smaller or larger factor?

| Criterion | `g` near `1` | Larger `g` |
|---|---|---|
| Spare slots right after expansion | Usually fewer | Usually more |
| Expansion frequency over long growth | Higher | Lower |
| Total element-transfer work in append sequence | Tends to be larger | Tends to be smaller |
| Peak buffer size per expansion | Target size usually smaller | Target size usually larger |
| Cost of a single expansion | Depends on `size` and move cost | Still depends on `size`; `g` alone does not make copying `n` elements cheap |

Distinguish **expansion count** from **cost per expansion**: a large factor spaces expansions farther apart, yet when an expansion occurs, all existing elements may still have to be moved. Conversely, a smaller factor does not guarantee lower memory usage at every specific moment.

### When to prefer a larger factor

A program frequently appending millions of elements, where elements have high move cost and ample spare memory is available, may evaluate a larger factor to reduce reallocations. However, **individual expansion latency** and peak memory impact must be checked; amortized `O(1)` does not ensure every single operation finishes fast.

### When to prefer a smaller factor

If element counts frequently stop right after an expansion, memory budgets are tight, or many small arrays coexist simultaneously, reducing the empty-slot ratio may be worthwhile. In exchange, the program may pay higher allocation and element-transfer costs, especially if those arrays keep growing.

**There is no single best factor for all systems.** A general-purpose library must balance many kinds of programs, so default policies are usually the result of overall optimization. Values like `1.5` or `2` should not be treated as fixed promises of every library.

## 11. Known element count beforehand: reserve to avoid repeated growth

If it is already known that an array will need to hold roughly `N` elements, **pre-reserving capacity** is a direct way to reduce expansions:

```cpp
#include <vector>
#include <cstddef>

void collect(std::size_t count) {
    std::vector<int> values;
    values.reserve(count);  // Allocate room for at least count elements.

    for (std::size_t i = 0; i < count; ++i) {
        values.push_back(static_cast<int>(i));
    }
}
```

In the C++ example, `reserve(count)` guarantees `capacity() >= count` on success. Afterward, up to `count` `push_back` calls **require no reallocation due to insufficient capacity**. `reserve` **does not change `size()`** and does not create `count` initialized elements.

This is a crucial distinction:

- **`reserve(N)`:** requests enough spare memory for at least `N` elements while keeping existing element count unchanged.
- **`resize(N)`:** changes logical element count to `N`; may construct or destroy elements and may also trigger reallocation.

Calling `reserve` on a vector that **already has elements** and needs capacity growth may itself have to move existing elements, costing `O(n)`. Therefore, it is best to pre-reserve when the requirement is known and before bulk appends.

Several ecosystems have similar mechanisms, such as Rust's `Vec::with_capacity`/`reserve` or Java's `ArrayList.ensureCapacity`. Exact allocation policies depend on the library. Standard Python `list` does not provide an equivalent public `reserve` method; one should not rely on the internal growth factor of a specific interpreter version.

### Reserve can also be wasteful

If `N` is overestimated and actual data has only `n \ll N`, the pre-reserved buffer can still occupy substantial memory while few elements are used. Base `reserve` on **reliable realistic estimates** combined with usage monitoring, rather than defaulting to a huge capacity "just to be safe".

## 12. When removing elements: shrinking capacity and grow–shrink oscillation

After many deletions, `size` can become much smaller than `capacity`. Should it shrink immediately? If every deletion returned newly freed slots and the next operation appended, the array could continuously reallocate and move data. Such rapid grow–shrink oscillation near a threshold is called **thrashing**.

A commonly taught strategy when using growth factor `2` is:

1. **Double** when full: `size == capacity` and adding an element.
2. **Halve** when `size ≤ capacity/4` (while keeping a minimum capacity if the design requires).

The `1/4` shrink threshold lies far away from the full growth threshold. After shrinking from `C` down to `C/2`, the new array has at most `C/4` elements: a substantial number of appends are needed before filling again. Thanks to the **buffer zone between the two thresholds**, adding one element will not immediately trigger growth, nor will deleting one immediately trigger shrinking.

Example:

```text
capacity = 16, size = 4
    ↓ shrink policy when size <= capacity/4
capacity = 8,  size = 4
    ↓ append one element
capacity = 8,  size = 5   (no growth needed yet)
```

With well-spaced grow/shrink thresholds, amortized analysis can apply to sequences of both `append` and `pop`. However, **specific thresholds are a design policy**, not a mandatory rule for all dynamic arrays.

In C++, `std::vector::clear()` destroys elements yet **does not reduce `capacity()`**. `shrink_to_fit()` is only a request to trim storage, with no guarantee of reducing capacity. In real systems, returning memory and keeping memory for reuse both have costs; choosing between them depends on how often data grows back.

## 13. Real-world performance also depends on element type and allocator

Amortized `O(1)` proofs generally rely on assuming **the cost of moving one element is constant**. This is a useful assumption, yet must be checked against the element type:

- Array of fixed-size integers: copying/moving one value can be very cheap.
- Array of objects holding strings or buffers: **deep copying** can scale with the internal data size of each object.
- Array of pointers/smart pointers: moving a **handle** differs greatly from copying the entire target object.
- Types without move support or with special exception rules: libraries may choose copy strategies to uphold exception-safety guarantees.

The **allocator** also matters: sometimes it can expand a memory region in place, avoiding element transfers; when it cannot, another block must be allocated. Cache locality, fragmentation, size classes, virtual memory management, and multithreading all affect real measurements.

In particular, **an append causing reallocation can invalidate element addresses**, so structure selection is not merely a trade-off between time and bytes. If an algorithm needs stable references to individual objects across insertions, consider storing objects separately and holding handles in the array, or using a structure with suitable reference stability rules. Linked lists can avoid moving nodes on insertion, yet pay per-node allocation costs and typically `O(n)` indexed access.

## 14. Comparison with other data structures

Dynamic arrays are only one choice in the data structures course. Place them alongside structures serving different operation needs:

| Need | Dynamic array | Worth considering instead |
|---|---|---|
| Frequent read of `i`-th element | `O(1)` via indexed access | Fixed array is also `O(1)` if size is known beforehand |
| Many appends at the end | `O(1)` amortized with proportional growth | Queue/deque depending on front/back semantics |
| Insert/delete at front or middle | Usually `O(n)` due to shifting elements | Linked list if node position is already known; must count search cost |
| Contiguous element storage for cache efficiency | Usually favorable | Fixed array or other contiguous structures |
| Requires unchanged node addresses across additions | Reallocation may invalidate references | Node-based structure or handles to separately allocated objects |
| Needs extracting highest-priority element | Dynamic array is backing storage; does not provide priority order itself | Binary heap is typically implemented on a dynamic array |
| Key-based lookup | Linear scan unless further organized | Hash table / search tree, depending on ordering and guarantees needed |

A dynamic array often **serves as the underlying storage layer** of stacks, binary heaps, or some circular-array queues. The growth factor of the underlying buffer can influence the latency and memory of the abstract structure above, even though its logical operations stay the same.

## 15. Process for choosing a strategy for an application

Suppose you are designing an event buffer for a system. Event counts fluctuate with load, sometimes spiking and then dropping. One can ask in sequence:

**Step 1 — Characterize the workload.** What are typical and peak element counts? Does load grow smoothly or in spikes? How long does the buffer stay at high size?

**Step 2 — Price the three costs.** How many bytes does one element take? Is move/copy cheap? Is there a maximum latency requirement per append, or is good throughput sufficient?

**Step 3 — Identify lifetime constraints.** Do other components hold pointers into elements? Can reallocation invalidate references? Can indices or handles be used instead of raw pointers?

**Step 4 — Pick a preliminary policy.** Use a reasonable factor `g > 1` if size is unknown; pre-allocate via `reserve` if a reliable estimate exists; pick a shrink threshold noticeably below the growth threshold.

**Step 5 — Simulate and measure.** On representative operation sequences, measure expansion count, total bytes transferred, spare capacity over time, and peak memory. In the real program, measure `append` latency distribution, not just average time.

**Step 6 — Test edge cases.** Test `size = 0`, full capacity, very large sizes, allocation failure, interleaved append/pop, element types with expensive destructors or moves, and integer overflow when computing `new_capacity × element_size`.

### Scenario-based selection examples

**Scenario A: large workload, unknown n, ample memory.** Proportional growth is reasonable because it keeps total element-transfer cost linear. Different factors can be tested on real data to evaluate allocation counts and peak memory.

**Scenario B: batch workload, exact 100,000 elements known.** Calling `reserve(100000)` before adding avoids stepping capacity through multiple levels; verify whether the data truly reaches that size.

**Scenario C: thousands of small arrays coexisting.** Spare slots per array can sum to considerable memory. Object overhead, metadata, and allocator size classes are also worth measuring, not just `capacity - size`.

**Scenario D: hard per-operation deadline.** A dynamic array with `O(1)` amortized `append` still has calls that move `\Theta(n)` elements. If latency spikes are unacceptable, pre-allocate a sufficiently large region or use a structure/memory layout with a different allocation strategy and suitable guarantees.

## 16. Common misconceptions

1. **"Append is `O(1)` so all additions are equally fast."** No. `O(1)` for `append` on a typical dynamic array is **amortized**, while a call triggering reallocation can take `\Theta(n)`.
2. **"Growing capacity by 10 slots each time is still `O(1)` amortized."** No; with a fixed increment and large `n`, total copying can be `\Theta(n^2)`.
3. **"Factor `g = 2` always consumes double the needed memory."** No. Capacity jumps in steps; when nearly full, spare memory is near 0. Right after growth, spare slots approach 50% **of capacity** in the large limit.
4. **"A smaller factor definitely saves memory for every `n`."** No. The two sequences of expansion milestones differ, so at a specific size the opposite can occur.
5. **"Amortized cost is expected cost."** No. This amortized analysis requires no probability.
6. **"`reserve(N)` makes the array contain N elements."** No. `reserve` raises minimum capacity; `size` stays unchanged.
7. **"Deleting all elements immediately returns memory to the OS."** Not necessarily. The structure, allocator, or runtime may keep capacity for reuse.
8. **"Relocating memory only affects speed."** No. It can invalidate references/iterators, cause peak memory spikes, and affect exception safety.

## 17. Applied exercises

**Exercise 1 — Counting transfers.** An initially empty array has `capacity = 1` and uses `g = 2`. Append 9 elements. Compute capacity milestones, expansion count, total old elements moved, and final spare slots.

**Hint:** Milestones `1 → 2 → 4 → 8 → 16`, 4 expansions, total moved `1 + 2 + 4 + 8 = 15` elements; finally `size = 9`, `capacity = 16`, 7 spare slots.

**Exercise 2 — Spare slot ratio.** An array grows from `capacity = 1000` to `1500` when adding the 1001st element. How many spare slots exist? What are the spare ratios relative to `capacity` and to `size`?

**Hint:** Spare `1500 - 1001 = 499` slots; ratios `499/1500 \approx 33.27\%` of capacity and `499/1001 \approx 49.85\%` of element count.

**Exercise 3 — Explaining amortization.** Why can a single append take `\Theta(n)`, yet a sequence of `n` appends with `g = 2` still take only `O(n)` copying and writing work?

**Hint:** Expansions transfer roughly `1, 2, 4, 8, …` elements; the geometric sum is less than a constant times `n`. Adding `n` writes of new elements remains `O(n)`.

**Exercise 4 — Peak memory.** An array is full at `C = 5000` positions, 16 bytes each. It grows by `g = 2` and must allocate the new region before discarding the old one. Estimate total bytes occupied simultaneously by both buffers during the transfer?

**Hint:** `(5000 + 10000) × 16 = 240000` bytes, excluding metadata and other temporary copies.

**Exercise 5 — Shrink policy.** Why can shrinking as soon as `size < capacity` cause thrashing, whereas halving when `size ≤ capacity/4` is less prone to oscillation?

**Hint:** Shrinking right near the full threshold can make the very next append expand immediately. The 1/4 threshold creates a sizable buffer zone between the post-shrink state and the full state.

**Exercise 6 — Choosing between two strategies.** A system processes 50,000 objects with high move cost under a moderate RAM limit. Use `g = 1.25` or `g = 2`? State what information should be measured before concluding.

**Hint:** Compare expansion count and total bytes moved, spare slots over time, peak memory, latency spikes, move/copy cost, actual growth rate, and `reserve` feasibility. There is insufficient information to choose from `g` alone.

## 18. Summary

A dynamic array achieves flexibility by maintaining **`capacity ≥ size`**. Each expansion must balance two goals:

- **Growing more:** typically fewer allocations/moves across an `append` sequence, yet may create more spare memory and raise peak memory.
- **Growing less:** typically reduces spare slots right after expansion, yet may cause more allocations and data transfers.

With a **fixed factor `g > 1`**, total element-transfer work across `n` appends is `O(n)` in an appropriate cost model, so `append` has **amortized `O(1)` cost**. The upper bound on transfers contains a factor depending on `g/(g-1)`, while the spare-slot ratio right after expansion is roughly `1 - 1/g` of capacity. That is the mathematical core of the trade-off.

In practical design, simultaneously examine **operation time, allocation count, copy/move cost, spare memory, peak memory, and reference validity**. Only then choose a growth factor, pre-allocate with `reserve`, or pick a shrinking strategy rather than relying on a single Big-O label.
