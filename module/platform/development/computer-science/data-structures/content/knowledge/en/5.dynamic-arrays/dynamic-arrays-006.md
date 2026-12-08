# Why Unit-by-Unit Capacity Growth Can Cause Quadratic Cost

In the **Dynamic Arrays** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course, we learn that an array can grow its element count while a program runs. However, **being able to grow in size** does not equate to **growing efficiently**. Whenever out of room, if we allocate a memory block larger by only one slot and copy all old elements over, sequentially appending `n` elements can take **Θ(n²)** time, even though only one element is added each time.

This lesson explains the exact mechanism behind quadratic cost, proves it by counting operations, distinguishes the cost of *one append* from *the entire sequence of appends*, and explains why real dynamic arrays typically grow **capacity** by a multiplicative factor or a strategy with sufficiently large increments. This is also the foundation for analyzing memory, invariants, and amortized cost of array-backed structures such as stacks, queues, and heaps; while helping compare with linked lists, hash tables, trees, and graphs.

## 1. Three concepts to distinguish: size, capacity, and buffer

A dynamic array is commonly implemented using a **contiguous storage region** (buffer) capable of holding more slots than the elements currently in use.

- **`size` / `length`:** number of elements logically belonging to the sequence.
- **`capacity`:** number of slots in the buffer that can hold elements without needing expansion.
- **Buffer:** current storage region. When no free slots remain, the implementation may request a new buffer, transfer existing elements, and discard the old buffer.

The fundamental invariant is:

```text
0 <= size <= capacity

Positions [0, size) hold logical elements.
Positions [size, capacity) are spare slots.
```

Example:

```text
size = 3, capacity = 5

Index:         0     1     2     3     4
Buffer:      [ A ] [ B ] [ C ] [ - ] [ - ]
               └──── 3 elements ────┘
                                   └─ 2 spare slots
```

When adding `D`, simply write to slot 3 and increment `size`. If later `size == capacity` and another element must be added, the array cannot write past the allocated memory. It must use an expansion mechanism.

A dynamic array still supports indexed read/write in **O(1)** under the random-access model. The capacity-growth policy mainly governs the cost of **appending elements when out of room** and the amount of spare memory.

### 1.1. Expansion procedure via copying

In the model commonly used for algorithm analysis, when the array is full:

1. Choose `new_capacity > capacity`.
2. Allocate a new buffer of `new_capacity` slots.
3. Copy the `size` existing elements from the old buffer to the new buffer.
4. Switch the management reference to the new buffer, then free the old buffer when appropriate.
5. Write the new element at the end, increment `size`.

If `k` elements existed before appending and expansion forces copying all of them, step 3 alone takes **Θ(k)** operations. Memory allocation/initialization also has its own cost, yet to prove quadratic behavior, counting **old elements copied** suffices.

**Important condition on the conclusion:** the Θ(n²) analysis below applies to the "capacity grows by exactly one unit" policy **combined with** expansions having to create a new storage region and transfer old data. An allocator might expand a memory region in place on some calls, so not every program requesting one extra slot necessarily performs the exact copy count of this model. An algorithm is not *guaranteed* fast if it relies on lucky in-place expansion.

## 2. Growing capacity by one slot: what happens?

Suppose we start with `size = 0`, `capacity = 0`. Whenever space is needed, we grow capacity by exactly **1**:

```text
if size == capacity:
    new_capacity = capacity + 1
    allocate(new_capacity)
    copy_all(size elements)
append(value)
```

With no spare region, every append must reallocate. The `i`-th append, counting from `i = 1`, encounters an array with `i - 1` old elements and must copy `i - 1` elements.

| Append # | `size` before append | New `capacity` | Old elements to copy | Cumulative copies performed |
|---:|---:|---:|---:|---:|
| 1 | 0 | 1 | 0 | 0 |
| 2 | 1 | 2 | 1 | 1 |
| 3 | 2 | 3 | 2 | 3 |
| 4 | 3 | 4 | 3 | 6 |
| 5 | 4 | 5 | 4 | 10 |
| 6 | 5 | 6 | 5 | 15 |
| ... | ... | ... | ... | ... |
| `n` | `n - 1` | `n` | `n - 1` | `0 + 1 + ... + (n - 1)` |

We can visualize the successive buffers:

```text
Add A: []                → [ A ]                  copy 0
Add B: [ A ]             → [ A | B ]              copy A
Add C: [ A | B ]         → [ A | B | C ]          copy A, B
Add D: [ A | B | C ]     → [ A | B | C | D ]      copy A, B, C
Add E: [ A | B | C | D ] → [ A | B | C | D | E ]  copy A, B, C, D
```

Not only must new elements be written into the buffer; old elements are relocated repeatedly. Element `A` is copied on every subsequent expansion, `B` is copied on all expansions after its arrival, and so on. **Cumulative** copy operations grow rapidly even though only one value is added each time.

## 3. Proof of Θ(n²) cost

Let `C(n)` be the total number of **old** elements that must be copied while appending `n` elements starting from an empty array.

With the grow-by-one policy requiring copying the array every time, we have:

```text
C(n) = 0 + 1 + 2 + ... + (n - 1)
     = n(n - 1) / 2
     = (n² - n) / 2
     = Θ(n²).
```

Why does this formula hold? Pair the first number with the last:

```text
0 + 1 + 2 + ... + (n - 2) + (n - 1)
│                                   │
└───────── pair sum = n - 1 ────────┘

Every symmetric pair sums to n - 1.
Summing the integers from 0 to n - 1 gives n(n - 1)/2.
```

Written in summation notation:

\[
C(n) = \sum_{k=0}^{n-1} k = \frac{n(n-1)}{2}.
\]

For sufficiently large `n`, the `n²` term dominates `n`, so we write **Θ(n²)**: having both an upper bound O(n²) and a lower bound Ω(n²) in the model considered.

Besides `C(n)` copies, each append needs at least one write of the new element, totaling `n` writes. Total element writes/moves are therefore:

```text
W(n) = n + C(n)
     = n + n(n - 1)/2
     = n(n + 1)/2
     = Θ(n²).
```

Even treating buffer allocation and metadata updates as constant cost, the copied element count alone suffices to create quadratic cost. If the implementation must also initialize the entire new buffer each time, total work increases further yet the **asymptotic order remains Θ(n²)** in this model.

### 3.1. Concrete numerical examples

| Elements added `n` | Old copies when growing +1: `n(n-1)/2` |
|---:|---:|
| 8 | 28 |
| 16 | 120 |
| 32 | 496 |
| 100 | 4,950 |
| 1,000 | 499,500 |
| 10,000 | 49,995,000 |

For `n = 10,000`, just to end up with 10,000 elements, the structure had to transfer nearly **50 million old elements** in total. This figure excludes the 10,000 writes of new elements and allocation overhead.

When `n` roughly doubles, total copy work nearly **quadruples** at large scale. That is the hallmark of quadratic behavior.

### 3.2. One append and a sequence of appends do not share the same complexity

Distinguish clearly:

- **One append when space remains:** O(1).
- **One append when full, growing +1 and copying:** Θ(n) where `n` is the element count before appending.
- **Appending `n` times consecutively from empty under +1 policy:** Θ(n²) total time.
- **Amortized cost over those `n` appends:** Θ(n²)/n = **Θ(n)** per append.

Saying "appending to a dynamic array is always O(1)" is **wrong** without specifying the capacity-management strategy. **Amortized** O(1) is proven for an appropriate **multiplicative** growth strategy, not automatically true for every resizable array.

## 4. Multiplicative growth: why does total cost drop to O(n)?

A common way to avoid copying on **every** append is reserving significant spare room when the array fills. For example:

```text
if size == capacity:
    new_capacity = max(1, 2 * capacity)
    allocate(new_capacity)
    copy_all(size elements)
append(value)
```

After growing from capacity 4 to 8, the array has four spare slots. Subsequent appends use the free space without copying; only when 8 slots fill up does it grow again.

```text
size=0 cap=0  → add A → cap=1  [A]
size=1 cap=1  → add B → cap=2  [A B]               copy 1
size=2 cap=2  → add C → cap=4  [A B C -]           copy 2
size=3 cap=4  → add D → cap=4  [A B C D]           copy 0
size=4 cap=4  → add E → cap=8  [A B C D E - - -]   copy 4
size=5 cap=8  → add F → cap=8  [A B C D E F - -]   copy 0
```

Points where old elements must be copied occur when pre-expansion capacities are:

```text
1, 2, 4, 8, 16, 32, ...
```

Let `C₂(n)` be total old elements copied after adding `n` elements from empty, with initial capacity 0 and first growth to 1. Then:

```text
C₂(n) = 1 + 2 + 4 + ... + largest power of 2 < n

       < 2n          (for n >= 1).
```

Reason: the sum of powers of 2 forms a geometric series:

\[
1 + 2 + 4 + \cdots + 2^m = 2^{m+1} - 1.
\]

If `2^m` is the last expansion before holding `n` elements, then `2^m < n` and:

```text
C₂(n) = 2^(m+1) - 1
      < 2n.
```

In particular, **copied elements have an O(n) bound**. Adding the `n` writes of new elements, total work to add `n` elements is **Θ(n)** in the model considered. The **amortized cost of `append` is Θ(1) per append**.

This is not a conclusion that every append takes O(1). An append when capacity is 1,024 can still have to copy 1,024 elements to a new buffer. What the analysis guarantees is that **such slow calls are sparse enough** that total cost over a long sequence grows only linearly.

### 4.1. Visual comparison of elements to copy

| Elements added | Grow capacity +1 | Grow capacity ×2 |
|---:|---:|---:|
| 8 | 28 | 7 |
| 16 | 120 | 15 |
| 32 | 496 | 31 |
| 100 | 4,950 | 127 |
| 1,000 | 499,500 | 1,023 |
| 10,000 | 49,995,000 | 16,383 |

The figures in the ×2 column assume starting at capacity 0, first growth setting capacity to 1, doubling each subsequent time, and every buffer change copying old elements. For instance, to hold 100 elements, expansions happened at 1, 2, 4, ..., 64; total old elements copied is 127.

**Growing ×2 is not mandatory.** Many implementations use another factor or a hybrid strategy. What keeps total copies at O(n) is that expansions create enough spare capacity that expensive copies do not occur too frequently.

## 5. Proving amortized cost via the aggregate method

**Amortized analysis** examines an entire sequence of operations, then distributes total cost across each operation. This is an asymptotic argument, **not** a statistical average over random inputs.

With capacity doubling:

1. Each `append` writes one new element: `n` writes total.
2. Buffer growths copy `1 + 2 + 4 + ...` old elements: `< 2n` copies total.
3. Total work in the model is `< 3n`, i.e., O(n).
4. Divide by `n` `append` calls: O(1) amortized.

Summary formulas:

```text
T(n appends)
  = O(n new writes) + O(total copied elements)
  = O(n) + O(n)
  = O(n)

Amortized cost per append
  = O(n) / n
  = O(1).
```

With the +1 policy:

```text
T(n appends)
  = O(n new writes) + Θ(n² copies)
  = Θ(n²)

Amortized cost per append
  = Θ(n²) / n
  = Θ(n).
```

No special probability distribution over elements is needed for the amortized result. Which elements are added does not change the capacity sequence chosen by the policy.

### 5.1. What if each expansion adds a constant `k > 1` slots?

Suppose capacity grows by **5 slots** whenever full:

```text
capacity: 0, 5, 10, 15, 20, ...
```

Expansions drop roughly fivefold compared to +1, yet each expansion must still copy a number of elements proportional to current size. To hold `n` elements, total copies are roughly:

```text
5 + 10 + 15 + ... + near n.
```

That is still the sum of an arithmetic progression. With fixed `k`, total copy work grows as **Θ(n²/k) = Θ(n²)** as `n` increases. Adding 5, 10, or 100 slots at a time may improve the constant factor in practical runtime, yet **does not change the order of growth** if the step size is always a constant independent of `n`.

### 5.2. What if growing by a factor `g > 1`?

Suppose whenever full, capacity increases roughly `g`-fold with fixed `g` greater than 1, with a rounding rule ensuring at least one slot is added. Capacity milestones form a sequence with geometric growth. The sum of old buffer sizes to copy is bounded by a constant multiple of the final size, hence **O(n)** for `n` appends from empty in a reasonable growth model.

The factor `g` affects the trade-off:

- `g` near 1: fewer spare slots yet more frequent expansions, with potentially large copy constant.
- Large `g`: fewer expansions, yet may retain more unused memory.
- Any fixed factor `g > 1`, if following a proper geometric strategy, can support **O(1) amortized** for appending at the end.

Do not equate **same asymptotic complexity** with **equal real-world performance**. Two policies that are both O(1) amortized still differ in memory bandwidth, allocation counts, and spare memory.

## 6. Python simulation: measuring copied elements

We can build a small dynamic array to **control the growth policy** and count copies. Python `list` already has its own memory-management mechanism; the following example deliberately creates a new buffer on every expansion to illustrate the algorithm, and **does not accurately simulate Python `list`'s capacity strategy**.

```python
class MeasuredArray:
    def __init__(self, growth: str):
        if growth not in ("one", "double"):
            raise ValueError("growth must be 'one' or 'double'")
        self.growth = growth
        self._buffer = []
        self.size = 0
        self.capacity = 0
        self.copied = 0
        self.reallocations = 0

    def append(self, value):
        if self.size == self.capacity:
            if self.growth == "one":
                new_capacity = self.capacity + 1
            else:
                new_capacity = max(1, self.capacity * 2)

            new_buffer = [None] * new_capacity
            for i in range(self.size):
                new_buffer[i] = self._buffer[i]
                self.copied += 1

            self._buffer = new_buffer
            self.capacity = new_capacity
            self.reallocations += 1

        self._buffer[self.size] = value
        self.size += 1

    def values(self):
        return self._buffer[:self.size]


def simulate(n: int, growth: str):
    arr = MeasuredArray(growth)
    for value in range(n):
        arr.append(value)
    assert arr.values() == list(range(n))
    return arr


for n in (8, 16, 32):
    one = simulate(n, "one")
    double = simulate(n, "double")
    print(
        n,
        "copies:", one.copied, double.copied,
        "reallocations:", one.reallocations, double.reallocations,
    )
```

Expected output:

```text
8 copies: 28 7 reallocations: 8 4
16 copies: 120 15 reallocations: 16 5
32 copies: 496 31 reallocations: 32 6
```

With the +1 policy, reallocation occurs after **every** append. With ×2, reallocations when adding `n >= 1` elements are only about `1 + log₂(n)`. Counting this makes two distinct things directly visible: **the number of allocations** and **the total volume of copied elements**.

**Measurement details:** this program counts moved elements, not wall-clock time. Python runtime also depends on the interpreter, allocator, CPU cache, and the cost of initializing `[None] * new_capacity`. Operation-counting models work well for explaining complexity; real benchmarks must measure with representative inputs and environments.

## 7. Comparison table of capacity management strategies

Assume adding `n` elements from empty, where each expansion copies all old elements and each copied/written element has constant cost.

| Strategy | Total old elements copied | Amortized cost per append | Typical free memory |
|---|---:|---:|---|
| Grow capacity **+1** when full | Θ(n²) | Θ(n) | Almost no empty slots right after an append. |
| Grow capacity **+k** with fixed `k` | Θ(n²), factor depends on `k` | Θ(n) | Up to nearly `k - 1` slots before next expansion. |
| Grow capacity **×2** when full | O(n) | O(1) | Can have many spare slots; capacity under roughly twice size when size > 0. |
| Grow **×g**, fixed `g > 1` | O(n) | O(1) | Capacity exceeds size by a ratio depending on `g`. |
| **Pre-allocate `n` slots from start** when exact `n` is known | No re-copying from expansion during `n` appends | O(1) for each element write, after preparation cost | No excess needed if `n` is exact final count; must know scale upfront. |

In the last row, the cost of **allocating/initializing the initial container** must be included in total construction work: initializing `n` slots usually takes O(n), and writing `n` values takes O(n). Thus the total remains Θ(n) in the standard model, even with no old-element re-copying.

In the two multiplicative-growth rows, a **single expansion** can still take Θ(n) time and require a new Θ(n)-slot buffer. The table describes **the entire operation sequence** and amortized cost, not that every insertion is equally fast.

## 8. Memory trade-off: fewer spare slots vs. many transfers

An understandable objection to doubling is: "Why keep unused slots when we could add just one slot and waste no capacity?"

The answer lies in optimizing **both time and memory**, and accounting for **peak memory** during expansion.

### 8.1. How does each policy use spare memory?

With +1 growth from empty, right after appending we usually have `capacity = size`, meaning no empty slots. This minimizes **spare memory held in steady state** at the cost of nearly continuous allocation/data transfer.

With ×2 growth, when the array fills at `capacity = c` and the `(c + 1)`-th element is appended, new capacity is `2c`. Most of the new slots may initially be empty:

```text
Before expansion:      size=8, capacity=8
                       [x x x x x x x x]

After 9th element:     size=9, capacity=16
                       [x x x x x x x x x - - - - - - -]
                                         7 spare slots
```

Buffer memory remains **O(n)** when capacity grows by a fixed factor and `n` is the current element count. In the standard ×2 strategy starting from 1 and expanding only when full, capacity for `n >= 1` is the smallest power of 2 not less than `n`, so:

```text
n <= capacity < 2n      (for n >= 1).
```

Thus a noticeable fraction may be reserved, yet **it does not raise memory order to O(n²)**. Both +1 and ×2 use O(n) slots for the active buffer; the biggest difference is **total expansion work** over many appends.

### 8.2. Peak memory during reallocation

When swapping buffers, the system may temporarily hold **both the old and new buffers** before freeing the old one. With old capacity `c` and new `2c`, temporary container storage can reach roughly `3c` slots, excluding metadata or allocator-held memory. This is still O(n) yet can matter if memory is tightly constrained.

With +1 growth, old memory of capacity `c` and new of `c + 1` can also coexist during transfer, meaning **peak memory can be nearly double** the needed buffer, even though no spare slots remain right after the operation.

Therefore, **fewer spare slots after each append does not always mean lower peak memory**, especially when the implementation is forced to make a copy.

### 8.3. Cost depends on elements stored in the array

In Python, a `list` stores **references** to objects, so when the buffer changes, the interpreter usually only moves references in the internal buffer; it does not deep-copy user objects. Conversely, in an array storing large structs directly by value in another language, moving can be more expensive.

Big-O of moved element count remains useful, yet actual time per element depends on value size, cache, memory, and copy mechanism.

## 9. Distinguishing other quadratic causes in array operations

Θ(n²) cost can arise from multiple causes. Do not blame every slow dynamic array behavior on capacity growth policy.

### 9.1. Inserting at the front of the array

Even when a dynamic array grows capacity very efficiently, inserting an element at the **front** must shift old elements backward to preserve positional order:

```python
values = []
for x in range(10_000):
    values.insert(0, x)  # The i-th call may shift roughly i elements.
```

Total shifted elements across `n` front insertions can be `0 + 1 + ... + (n-1) = Θ(n²)`. In this case, **changing the capacity growth policy does not eliminate shifting cost from front insertions**. If frequent operations at both ends are needed, a `deque` or suitable linked structure may be better.

### 9.2. Creating a new list on every concatenation

The snippet below does not use `append` and deliberately builds a new list on each iteration:

```python
values = []
for x in range(10_000):
    values = values + [x]  # Concatenation builds a new list, copying old elements.
```

In Python, `values + [x]` creates a new list containing all old elements and the new value, so total cost is Θ(n²) even though `list.append` is optimized.

Conversely:

```python
values = []
for x in range(10_000):
    values.append(x)      # Uses in-place append API, typically O(1) amortized.
```

The difference is between **making a full copy every time** and **reusing a buffer with spare room**. When analyzing complexity, look at the operation actually invoked.

### 9.3. Building an ordered structure from middle insertions

An array must always maintain sorted order. Each insertion at the proper position may have to shift O(n) elements, so adding `n` values unfavorably can cost Θ(n²) total time even when capacity growth is already O(1) amortized.

To reduce cost when all data is available, consider **collecting elements and sorting** once in O(n log n) with a suitable algorithm, or sorting a new batch and merging with the old array. The cost of maintaining a sorted invariant is a separate trade-off from buffer allocation cost.

## 10. Relation to other data structures

A **dynamic array** is a common implementation building block of many structures:

| Structure | Role of dynamic array | Consequence of +1 growth policy |
|---|---|---|
| **Stack** implemented with array | `push` appends at end; `pop` deletes at end. | If every `push` when full must copy all elements, `n` `push` calls can take Θ(n²), even though one `push` with space left is O(1). |
| **Queue/deque** using circular buffer | Enqueue at tail and dequeue at head via circular indices. | If the queue must grow its buffer and copy everything whenever full, a sequence of enqueues can also incur quadratic cost. |
| **Binary heap** | Heap nodes typically reside in an array; `push` appends then sifts up. | Besides O(log n) heap adjustment each time, +1 growth can add Θ(n²) total buffer expansion work across `n` `push` calls. |
| **Hash table** | Buckets typically sit in an array. | Table expansion needs relocating/rehashing entries; similar amortized principles apply, though load factor and hash function must be considered. |
| **Adjacency-list graph** | Each vertex's neighbor list can be a dynamic array. | High-degree vertices cause neighbor lists to expand; if allocated +1 and copied each time, cumulative cost for that list can be quadratic in vertex degree. |
| **Linked list** | Adds new nodes without moving a whole contiguous buffer. | Avoids this buffer-expansion issue, yet pays pointer and per-node allocation costs and usually lacks O(1) indexed access. |
| **Linked tree** | Grows node count via new nodes/paths. | Not subject to reallocating one shared buffer for all nodes like a contiguous array, yet has its own link, balancing, or indexing maintenance costs. |

The takeaway is that **the underlying cost of a sub-structure can propagate upward to the structure using it**. When reading specs like "stack push O(1) amortized" or "heap push O(log n)", understand the assumptions about container management and invariant restoration.

## 11. When should capacity be set beforehand?

If it is known upfront that roughly `n` elements must be held, **reserving capacity** can reduce expansions:

- In C++, `std::vector::reserve(n)` requests capacity enough for at least `n` elements; size does not increase just from `reserve`. Reserving may need to allocate/move existing elements depending on current capacity.
- With Python `list`, there is no public `reserve` method like `std::vector`. The expression `[None] * n` creates **n logical elements** with value `None`; it is not a capacity-only command.
- When the maximum bound is fixed and tight, a fixed buffer may fit if the application handles the "full" state explicitly.

Allocating enough upfront is especially useful in batch processing or building a structure from a known element count, yet carries a trade-off: overestimating keeps most memory unused; underestimating still forces later expansion.

In memory-constrained structures like embedded or real-time systems, an option may be **fixed capacity** and accepting insertion failures when full, rather than letting unexpected reallocation latency appear on a critical path.

## 12. Common mistakes

1. **Equating size and capacity.** An array with size 5 and capacity 8 can still append three elements without relocating the buffer.
2. **Inspecting only a single append.** Appending into a buffer with space left is O(1); one must look at thousands of appends to see the difference among growth strategies.
3. **Saying +1 growth is always Θ(n²) in every system.** The conclusion requires a reallocate-and-copy model; an allocator's ability to expand in place can make an expansion cheaper.
4. **Saying ×2 growth makes every append O(1).** A call triggering expansion can still be O(n); O(1) is **amortized cost** over a sequence.
5. **Confusing amortized cost with probabilistic expectation.** Amortized analysis needs no randomness; it spreads total work bounds across many operations.
6. **Thinking adding a constant 10 or 100 slots already turns it into O(n).** That only improves the constant factor; if the step size is constant, total copy work remains Θ(n²) in `n`.
7. **Ignoring spare memory when doubling.** Multiplicative growth reduces copies yet can hold many empty slots; memory limits must be checked.
8. **Confusing buffer copying with object deep copying.** In a list of references, pointed-to objects can remain the exact same objects after the buffer is replaced.
9. **Forgetting shift costs of middle/front insertion.** Good allocation policy does not make `list.insert(0, x)` become O(1).
10. **Confusing `a = a + [x]` with `a.append(x)` in Python.** Concatenation creates a new list every time and can be quadratic, even though `append` is typically O(1) amortized.

## 13. Self-check

**Question 1.** An empty array grows capacity by exactly one slot and must copy all old elements whenever full. After 6 appends, what is the total number of old elements copied?

**Answer:** `0 + 1 + 2 + 3 + 4 + 5 = 15`. Total time to append 6 elements in the model is the copy count plus 6 new-value writes; as `n` varies, the total grows as Θ(n²).

**Question 2.** Why is `append` on a ×2-growing dynamic array called **amortized** O(1), even though some calls copy thousands of elements?

**Answer:** Expansions occur when capacity hits 1, 2, 4, 8, ...; total elements copied over `n` appends is only O(n). Dividing by `n` appends yields O(1) amortized, though an individual call right at expansion time can still be O(n).

**Question 3.** Does growing capacity by 16 slots each time fundamentally solve quadratic cost?

**Answer:** Not in a model requiring data copying after every expansion. A step of 16 is a constant; old buffer sizes still form an arithmetic progression with total Θ(n²), only reducing the constant factor compared to +1.

**Question 4.** For an array growing ×2 from capacity 0, after adding 16 elements, how many total old elements have been copied?

**Answer:** `1 + 2 + 4 + 8 = 15`; the initial allocation to capacity 1 has no old elements to copy.

**Question 5.** If a program runs `values = values + [x]` in every loop iteration, does Python `list`'s efficient capacity policy save it from Θ(n²)?

**Answer:** No. The `+` operator builds a new list from the entire old list and new element each time; total old-element copies form an arithmetic series. Use `append` when wanting in-place addition.

**Question 6.** A structure grows capacity ×2 yet always inserts elements at the front to preserve positional order. Is a sequence of `n` front insertions guaranteed O(n) total?

**Answer:** No. Shifting old elements on every front insertion still leads to Θ(n²) total; capacity growth only controls **reallocation** cost, not **positional shifting** cost.

**Question 7.** Why does growing capacity ×2 still require only O(n) active memory even though nearly half the slots can sometimes be unused?

**Answer:** For `n >= 1` in the standard doubling model, `n <= capacity < 2n`. The active buffer is always at most a constant factor larger than the logical element count, so it remains O(n).

**Question 8.** If known for sure from the start that 1,000,000 elements must be stored, is there a way to avoid repeated copying during growth?

**Answer:** Pre-reserve sufficient capacity or allocate the corresponding buffer before adding (if language and API support it), then write elements into the new slots. Initial allocation/initialization cost and spare memory must be accounted for, yet repeated copying of already-added elements due to running out of room is avoided.

## Summary

- **Unit-by-unit capacity growth** means that, in a model forcing reallocation and full copying whenever full, total elements copied across `n` appends is `0 + 1 + ... + (n-1) = n(n-1)/2 = Θ(n²)`.
- **Multiplicative capacity growth** such as ×2 keeps total elements copied across `n` appends at O(n), giving **O(1) amortized per append at the end**; a single call on a full buffer can still be O(n).
- **Spare memory and copy count are a trade-off:** multiplicative growth uses an O(n) buffer yet may leave spare slots, in exchange for sharply reducing total expansion work.
- **Do not confuse cost sources:** front insertion, middle insertion, or repeatedly creating new lists can also be Θ(n²) from shifting/copying, regardless of capacity growth policy.
- **Proper data structure analysis** must state the invariant `0 <= size <= capacity`, capacity growth policy, allocation model, and cost of the entire operation sequence.
