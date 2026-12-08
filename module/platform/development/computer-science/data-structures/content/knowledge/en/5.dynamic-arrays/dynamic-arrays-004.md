# Why Exponential Capacity Growth Gives Constant Amortized Cost

A dynamic array allows adding elements without knowing the maximum number of elements beforehand. When out of space, the array allocates a larger storage region and transfers old data into it. A single expansion like this can take **O(n)** time, yet when capacity grows **exponentially** (for instance, doubling), we can still guarantee **O(1) amortized time per append at the end**.

It may sound paradoxical: if an `append` command sometimes has to copy the entire array, why call the cost constant? The answer lies in **the total work across a sequence of operations**: expensive copies happen increasingly rarely when capacity grows by a factor greater than 1.

This is the centerpiece of the **Dynamic Arrays** chapter in the data structures course. Understanding the expansion mechanism also explains the cost of array-backed stacks, circular queues, heaps, and hash tables, while evaluating the trade-offs among **time, memory, and representation invariants**.

After this lesson, you will be able to:

- Distinguish the number of existing elements (*size*) from allocated capacity (*capacity*).
- Identify when `append` takes O(1), when it can take O(n), and why O(1) **amortized** still holds.
- Prove the upper bound using **geometric series summation**, the **accounting method**, and the **potential method**.
- Compare exponential capacity growth with growing by a fixed amount each time.
- Analyze unused memory, peak memory during reallocation, and the limits of amortized guarantees.
- Distinguish append cost from middle insertion, front deletion, and operations maintaining invariants of other structures.

## 1. Size and capacity are two different quantities

A dynamic array has two key parameters:

- **Size** \(n\): number of logical elements currently present.
- **Capacity** \(c\): number of slots the current backing storage can hold before the next expansion.

The invariant to maintain is \(0 \le n \le c\). Valid elements occupy slots indexed from \(0\) to \(n-1\). Slots from \(n\) to \(c-1\) are merely **reserved** and must not be read as valid elements.

```text
size = 5, capacity = 8

Index:     0    1    2    3    4    5    6    7
           +----+----+----+----+----+----+----+----+
           | A  | B  | C  | D  | E  |    |    |    |
           +----+----+----+----+----+----+----+----+
           <----- 5 used slots -----><- 3 free slots ->
```

A fixed-size static array does not grow `capacity` automatically. A dynamic array adds logic to **swap storage regions when needed**. In common implementations like C++ `std::vector` or CPython `list`, the region holding elements or element references is managed to support O(1) indexed access.

**Ordering invariant:** Appending at the end does not alter the order of the \(n\) existing elements. After `append(x)`, the new element becomes the element at old index \(n\) and size increases to \(n+1\).

### Two cases of append

If **\(n < c\)**, a free slot remains:

1. Write `x` to slot index `n`.
2. Increment `n` by 1.

Operation cost is **O(1)** under the model where one write and counter update take constant time.

If **\(n = c\)**, the array is full:

1. Choose a new capacity \(c' > c\).
2. Allocate a container with \(c'\) slots.
3. Transfer the \(n\) existing elements or references to the new region.
4. Append `x` at the end, update size, and use the new region instead of the old one.

Because it must visit the \(n\) existing elements, a single `append` requiring expansion can take **Θ(n)**. This does not contradict O(1) amortized.

```text
Before:  [A][B][C][D]                   size=4, capacity=4

Expand:  [A][B][C][D][ ][ ][ ][ ]       capacity=8
                       ^
             copy 4 old elements

After adding E:
         [A][B][C][D][E][ ][ ][ ]       size=5, capacity=8
```

Here "copying" may only mean **copying references** in an array holding objects, or moving/copying element values depending on the data type and language. Growing capacity must not be equated automatically with **deep copying** the entire internal object graph.

## 2. Exponential growth strategy

A simple strategy is:

\[
c'=\max(1,2c).
\]

That is, when full, **double the capacity**. Starting from an initial capacity of 1, the capacity levels are:

\[
1,\ 2,\ 4,\ 8,\ 16,\ 32,\ 64,\ldots
\]

When capacity grows from \(c\) to \(2c\), we copy \(c\) existing elements. Yet afterward there are **roughly \(c\) new appends** before needing to expand again. These new appends do not have to copy old elements.

| Expansion # | Capacity before | Capacity after | Old elements to copy | Subsequent appends possible before next expansion |
|---|---:|---:|---:|---:|
| 1 | 1 | 2 | 1 | 1 |
| 2 | 2 | 4 | 2 | 2 |
| 3 | 4 | 8 | 4 | 4 |
| 4 | 8 | 16 | 8 | 8 |
| 5 | 16 | 32 | 16 | 16 |

In the last column, whether the append triggering the current expansion is counted must be stated clearly. **After an expansion triggered by adding one element**, size is \(c+1\) and new capacity is \(2c\), so exactly \(c-1\) free slots remain and **\(c\) more append commands** are needed before triggering the next expansion. The number of appends between expansions therefore grows at the same order as capacity.

We must distinguish:

- **Cost of a single append:** O(1) when not full; can be Θ(n) when full.
- **Amortized cost of an append:** O(1) over a sequence of operations, with a growth policy by a fixed factor greater than 1.
- **Total cost of \(m\) appends from an empty array:** Θ(m) in a model where writing/moving one element has constant cost.

To prove the third statement, we must **count the work of all expansions**.

## 3. Proof by summing the geometric series

Suppose we start from an empty array with capacity 1, and perform \(m \ge 1\) `append` calls. Each append includes one write of a new element. In addition, when full, all old elements must be copied.

Let \(q\) be the exponent of capacity **before the last expansion**, if any expansion occurred. The expansions copy:

\[
1,\ 2,\ 4,\ \ldots,\ 2^q
\]

elements respectively. The total number of copies is

\[
C(m)=1+2+4+\cdots+2^q=2^{q+1}-1.
\]

The last expansion from \(2^q\) to \(2^{q+1}\) only occurs when \(2^q\) elements already exist and the next element is being appended. Therefore \(m > 2^q\), which implies

\[
C(m)=2^{q+1}-1 < 2m.
\]

If no expansion occurred then \(C(m)=0\), which also satisfies the upper bound. The number of writes of new elements is \(m\). Hence the total number of write and copy operations is bounded by:

\[
T(m) \le m+C(m) < 3m = O(m).
\]

On the other hand, \(m\) appends must process at least \(m\) input values, so in this model \(T(m)=\Omega(m)\). Combining both directions:

\[
\boxed{T(m)=\Theta(m)}.
\]

Dividing the total by \(m\):

\[
\boxed{\text{Amortized cost per append} = \Theta(1).}
\]

That is the mathematical explanation for how **a few very expensive appends still have a constant amortized average**. We do not use an assumption that "append hits an expansion with low probability"; the proof holds for **every sequence of \(m\) append operations** under the doubling strategy described.

### Concrete example: adding 16 elements

Start with capacity 1, appending values 0 through 15 in turn.

- Writes of new elements: **16**.
- Expansions copy **1 + 2 + 4 + 8 = 15** elements respectively.
- Total cost in the single-slot write/move model: **16 + 15 = 31**, less than \(2 \times 16\).

Even though the 9th append must copy 8 elements, most remaining calls do not copy the entire array. If more elements continue to be added, total copies stay bounded by a constant times the number of appends.

### Why can't we sum \(n\) for every append?

An incorrect analysis often writes:

> "Each append **might** have to copy \(n\) elements, and there are \(n\) appends, so the total is O(\(n^2\))."

This remains **a loose upper bound** if one only takes the worst case of each individual operation. The mistake is assuming the most expensive operation can happen **consecutively**. With capacity doubling, after copying \(c\) elements, there must be Θ(\(c\)) more appends before the next large copy. Amortized analysis accounts for **dependencies across operations**.

## 4. Accounting method: prepaying to save for expansion

Aside from summing, one can picture each `append` paying **3 units of cost**:

- One unit to write the new element itself.
- Two units **saved** to pay for transferring elements during future expansions.

Because the actual total cost of \(m\) appends is less than \(3m\), this constant amortized fee suffices to pay for the entire sequence. A stricter accounting model manages non-negative credits on elements or on the structure; the core point is **each normal append accumulates a small budget, and expansions spend that accumulated reserve**.

This must not be interpreted as real money or CPU cycles actually set aside. **Amortized cost** is purely a technique for analyzing the total operation count.

### Verification via the potential method

We can write an independent, tighter proof. With the doubling strategy, **considering only sequences of appends**, define:

\[
\Phi(n,c)=\max(0,\,2n-c).
\]

Where \(\Phi\) is the **potential**, \(n\) is size, and \(c\) is current capacity. The potential is non-negative and equals 0 when \(n=0,c=1\). Define the amortized cost of an operation as:

\[
\hat{t}=t_{\text{actual}}+\Phi_{\text{after}}-\Phi_{\text{before}}.
\]

**Case where free slots remain:** actual cost is 1. Since \(n\) increases by 1 while \(c\) stays unchanged, \(\Phi\) increases by at most 2. Therefore:

\[
\hat{t}\le 1+2=3.
\]

**Case where array is full \(n=c\ge1\):** actual cost equals \(c+1\): moving \(c\) old elements and writing one new element. Before the operation \(\Phi=c\). After the operation \(n'=c+1\), \(c'=2c\), so \(\Phi'=2\). Therefore:

\[
\hat{t}=(c+1)+(2-c)=3.
\]

Thus **every append operation has amortized cost at most 3** in the chosen model. When summing over operations, the potential terms telescope:

\[
\sum_{i=1}^{m} t_i
=\sum_{i=1}^{m} \hat{t}_i+\Phi_0-\Phi_m
\le 3m,
\]

since \(\Phi_0=0\) and \(\Phi_m\ge0\). This also yields an O(\(m\)) bound.

**Limitation of the proof:** the potential formula and calculation above apply to the **doubling strategy and append-only sequences**. If `pop`, capacity shrinking, or other operations are added, the potential function and allocation policy must be rechecked; one cannot copy the proof verbatim while ignoring new operations.

## 5. Doubling is not mandatory: any fixed factor greater than 1 works

Suppose whenever full, capacity grows approximately by a factor \(r>1\), for instance:

\[
c'=\lceil rc\rceil
\]

with minimum capacity sufficient for the new element. For a **fixed** \(r\), the copy counts on expansion follow a geometric series with ratio roughly \(r\):

\[
1+r+r^2+\cdots+r^k
=\frac{r^{k+1}-1}{r-1}.
\]

If the final element count is \(m\), the largest capacity reached is O(\(m\)) when \(r\) is fixed, and the total slots copied is O(\(m\)). Therefore:

\[
T(m)=O(m),\qquad
\text{amortized append}=O(1).
\]

Counting the fact that each append must also write a new element, the total also has lower bound Ω(\(m\)), i.e., **Θ(\(m\))**. The result applies to factors around 1.5, 2, 3, … as long as the factor is **greater than 1 and does not vary with \(m\)**. For non-integer factors, rounding only affects constants or the first few capacities; it does not change the overall asymptotic order.

### Trade-offs when choosing factor r

| Growth factor | Trend in expansion count | Total copy volume | Spare slots after expansion |
|---|---|---|---|
| \(r\) close to 1 yet > 1 | More frequent expansions | Larger constant factor in copy cost | Usually fewer empty slots |
| \(r=2\) | Expansions spread out by powers of 2 | O(m) | Right after expansion, nearly half the slots may be unused |
| Large \(r\), e.g., 3 | Rarer expansions | Still O(m) | May retain more empty slots |

With capacity before expansion equal to \(c\), after expansion capacity is around \(rc\) while size is only around \(c+1\). The number of spare slots can be roughly \((r-1)c\), i.e., **Θ(n)** in the worst case, even though total memory remains O(n) for fixed \(r\).

Thus, exponential growth trades **linear spare capacity in the element count** to guarantee constant amortized cost. Practical choice of \(r\) must consider RAM, allocation factors, data movement cost, cache, and allocator characteristics.

### Memory cost during reallocation

At the moment of expansion, the system may need to hold both the old \(c\)-slot region and the new \(rc\)-slot region briefly. Peak memory for the container can reach roughly \((1+r)c\) slots, still in **O(n)** yet higher than steady-state memory. Some allocators expand in place, while others must allocate a new block and move data; one should not promise a fixed peak memory level across all runtimes.

The cost **per write or move of one element** is treated as O(1) in this analysis. For very large elements or complex copy operations, the corresponding move/copy cost must be added. For instance, a Python list in CPython usually holds **references** to objects; moving references does not automatically create deep copies of objects.

## 6. Why is growing capacity by a fixed amount not enough?

Suppose instead of doubling, each time the array is full we only increase capacity by **\(b\) slots**, where \(b\ge1\) is a constant.

The capacity levels are:

\[
b,\ 2b,\ 3b,\ 4b,\ldots
\]

To add \(m\) elements, there will be roughly \(q=\Theta(m/b)\) expansions. Those expansions may copy roughly:

\[
b,\ 2b,\ 3b,\ldots,\ qb
\]

elements respectively. Total copies are approximately:

\[
b(1+2+\cdots+q)
=\frac{bq(q+1)}2
=\Theta\!\left(\frac{m^2}{b}\right).
\]

If \(b\) is fixed, the total becomes **Θ(\(m^2\))**, i.e., amortized cost **Θ(\(m\)) per append**; no longer O(1).

Consider growing by **1 slot whenever full**:

| Appending to reach size | Capacity before | Elements to copy |
|---|---:|---:|
| 2 | 1 | 1 |
| 3 | 2 | 2 |
| 4 | 3 | 3 |
| 5 | 4 | 4 |
| ... | ... | ... |
| \(m\) | \(m-1\) | \(m-1\) |

Total copies after \(m\) appends:

\[
1+2+\cdots+(m-1)=\frac{m(m-1)}2=\Theta(m^2).
\]

Meanwhile, doubling capacity has total copies **less than \(2m\)**. Both approaches store the exact same \(m\) elements, yet linear vs. exponential capacity growth leads to two very different time orders.

**Key takeaway:** "Growing capacity when full" is not enough to conclude O(1) amortized. One must know **the growth rate of capacity** and prove that expensive copies are spaced sparsely enough across the sequence of operations.

## 7. Simulating a dynamic array in Python

Python provides `list.append`, yet does not expose capacity as a stable API across all implementations. To clearly observe the doubling mechanism and count copies, let us build an **integer-storing dynamic array model** using a backing list of fixed logical size.

```python
class DynamicIntArray:
    def __init__(self) -> None:
        self._size = 0
        self._buffer: list[int | None] = [None]  # initial capacity = 1
        self.total_copied = 0                     # only for measuring in example

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._buffer)

    def append(self, value: int) -> None:
        if self._size == self.capacity:
            new_capacity = self.capacity * 2
            new_buffer: list[int | None] = [None] * new_capacity

            # Copy exactly _size slots containing valid data.
            for i in range(self._size):
                new_buffer[i] = self._buffer[i]
                self.total_copied += 1

            self._buffer = new_buffer

        self._buffer[self._size] = value
        self._size += 1

    def get(self, index: int) -> int:
        if not 0 <= index < self._size:
            raise IndexError("index out of range")
        value = self._buffer[index]
        assert value is not None
        return value


a = DynamicIntArray()
for x in range(16):
    a.append(x)

assert len(a) == 16
assert a.capacity == 16
assert a.total_copied == 15  # 1 + 2 + 4 + 8
assert [a.get(i) for i in range(len(a))] == list(range(16))

a.append(16)               # Previously full: must double to 32.
assert len(a) == 17
assert a.capacity == 32
assert a.total_copied == 31  # Plus 16 slots just copied.
```

This is **policy-demonstration code**, not a faithful reproduction of a real allocator. `[None] * new_capacity` creates a Python backing list with its own allocation/initialization cost; the example deliberately counts only old **logical elements** transferred by the `for` loop. This approach allows verifying the invariant `0 ≤ _size ≤ capacity` and total copy count without relying on internal Python `list` sizing.

If adding a **middle insertion** method to this model, besides potential expansion, `n-k` elements must be shifted right. Hence, **O(1) amortized applies only to appending at the end** in the analysis above; it does not automatically make `insert(0, x)` O(1). Similarly, `pop(0)` on an order-preserving array will have to shift elements left.

### Observing total cost

| After total appends | Final capacity | Total old slots copied | New element writes | Total write/move steps |
|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 1 | 1 |
| 2 | 2 | 1 | 2 | 3 |
| 4 | 4 | 3 | 4 | 7 |
| 8 | 8 | 7 | 8 | 15 |
| 16 | 16 | 15 | 16 | 31 |
| 17 | 32 | 31 | 17 | 48 |
| 32 | 32 | 31 | 32 | 63 |

A single call at mark `17` is noticeably more expensive because 16 slots must be copied. Yet the number of appends between expansions keeps growing. The ratio **total steps / number of appends** remains bounded by a constant.

## 8. Are other operations also O(1) amortized?

**One cannot infer that automatically.** Amortized cost depends on the **operation**, **data organization**, and **capacity-change policy**.

| Operation | Typical time complexity | Reason |
|---|---|---|
| `append(x)` at end of doubling dynamic array | **O(1) amortized** | Rarely needs to move all data. |
| Access `a[i]` | **O(1)** | Computes location directly from index. |
| `insert(k,x)` preserving order | **O(n)** worst case | Shifts elements from `k` onward. |
| `pop()` at end, without shrinking capacity | **O(1)** | Only decrements size and clears link to last element. |
| `pop(0)` preserving order | **O(n)** | Shifts nearly the entire array left. |
| `reserve(c')` pre-allocating, if in API | **O(n)** when actually moving storage | Pays allocation cost eagerly at the reserve call. |

### When both appending and deleting, how should capacity shrink?

With a dynamic array that **does not shrink on pop**, popping at the end is usually O(1), yet capacity may stay large after many deletions, wasting memory.

If shrinking is desired, the naive approach is **halving capacity as soon as size drops to half**. That can cause **oscillation (thrashing)**:

1. Capacity is 8, size is 5.
2. Deleting one element brings size to 4; shrink capacity to 4, requiring copying 4 elements.
3. Appending one more element when array is full; expand from 4 to 8, copying 4 elements again.
4. Repeating the two operations near the threshold: each step can copy Θ(n) elements.

A common policy to **avoid oscillation** is doubling when full yet only shrinking (e.g., halving capacity) when size drops to **at most one quarter** of capacity, with a minimum capacity. The gap between the **expansion** threshold and the **shrinking** threshold creates a safety lag (*hysteresis*), ensuring enough cheap operations occur between large reallocations. A separate amortized analysis can then be established for both `append` and `pop`.

**Do not assume Python list or every library uses this exact one-quarter rule.** Growth factors, shrinking conditions, and complexity guarantees are details to check against the specific environment's contract.

## 9. Relation to stacks, queues, heaps, and hash tables

Proportional capacity growth appears in many data structures, yet **does not replace other invariants and costs**.

### Stack using a dynamic array

Place the stack top at the **end of the array**:

- `push` corresponds to `append` → O(1) amortized if capacity grows exponentially.
- `pop` at end → O(1) when not shrinking.
- `peek` reading end → O(1).

The **LIFO** invariant is preserved. If the top were placed at the front and inserted/removed there, shifting cost would become O(n).

### Queue using a circular array

With a **circular buffer**, instead of shifting elements after each dequeue, we advance the `front` index modulo capacity. Both `enqueue` and `dequeue` when space remains are O(1). If the circular array fills, a larger buffer can be allocated exponentially and elements copied in **logical FIFO order**. Total expansion cost of an `enqueue` sequence is analyzed similarly to a dynamic array, though dequeue/shrink policies must also be considered if present.

### Binary heap using a dynamic array

A heap uses an array to store a nearly complete binary tree. Exponential capacity growth makes the **auxiliary allocation cost of an insert sequence** O(1) amortized per call. Yet an insert may still need to **sift up** to maintain the heap invariant, taking O(log n) in the worst case. Thus, overall heap insertion cost is **O(log n)**, not O(1) merely from allocation optimization.

### Hash tables

A hash table usually needs to increase its bucket count when the **load factor** reaches a threshold; expansion may have to **rehash** many entries into the new table. If bucket count grows by a fixed factor, total rehashing cost across many insertions can be amortized. However, hash table insert/lookup complexity also depends on hash function quality, collision handling, and how the load factor is maintained. **Expected O(1) on lookup** and **O(1) amortized from expansion** are two different claims.

When designing an API, clearly state **which operations have amortized guarantees**, which have higher worst-case bounds, and where latency spikes can occur.

## 10. When must we care about worst-case latency?

Amortized analysis guarantees total cost over a sequence of operations, yet **does not promise every individual append finishes in constant time**. This has practical implications:

- **Interactive applications:** a single capacity growth can cause a noticeable pause when the array is very large.
- **RAM-constrained systems:** holding both old and new buffers simultaneously can exhaust memory, even though post-expansion capacity is still O(n).
- **Real-time systems with strict deadlines:** O(1) amortized may be insufficient; worst-case bounds or a design spreading growth work incrementally must be considered.
- **When approximate scale is known beforehand:** one can `reserve`/allocate expected capacity upfront to reduce expansions, in exchange for holding free slots earlier.

An approach such as a **segmented array** or a block-wise growing structure can reduce the cost of moving a single large buffer, at the trade-off of access overhead, metadata, and memory contiguity. No single structure is optimal for all operations.

**Factors to examine:** storage allocation cost, object size, data movability, invalidation of pointers/views/iterators when the buffer relocates, and invariants of the enclosing structure.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Append is O(1) so it never has to touch n elements." | An append on a full buffer can be Θ(n); only **amortized** is O(1). |
| "Taking worst-case O(n) and multiplying by m proves total Θ(m²)." | That is only a very loose upper bound. Expansions occur increasingly far apart. |
| "Growing by 1 slot or doubling has the same performance." | Growing by 1 slot usually gives Θ(m²) total copies; doubling gives O(m). |
| "Amortized means random average." | No. It is an analysis of **every operation sequence** under the defined model, needing no probability. |
| "Exponential growth makes extra memory only O(1)." | Reserved slots can be Θ(n); capacity remains O(n) for a fixed factor. |
| "A larger growth factor is always better." | Fewer allocations, yet may hold more empty memory and raise peak RAM. |
| "Shifting an array means deep-copying objects." | Many arrays store references or movable values; consider the element type. |
| "Append is O(1) amortized so middle insert is also O(1)." | Order-preserving middle insertion can still shift Θ(n) elements. |
| "One can shrink immediately when n halves without affecting the analysis." | Can cause continuous expand/shrink near the threshold; an anti-oscillation policy is needed. |
| "Exponential buffer growth suffices to make heap insert O(1)." | A heap must still sift to keep priority order, typically O(log n). |

## 12. Self-check exercises

**Question 1.** An empty array has initial capacity 1 and doubles when full. When adding 20 elements, which expansions occur? How many total old elements must be copied?

**Question 2.** Explain the difference between "worst-case cost of one append is O(n)" and "amortized cost per append is O(1)". Do the two statements contradict each other?

**Question 3.** If each full state only grows capacity by one slot, calculate total copy count when adding \(m\) elements starting from capacity 1. State the amortized cost per append.

**Question 4.** Under the doubling strategy, if capacity before expansion is 64, after an `append` triggering expansion, what are size, capacity, and free slot count?

**Question 5.** A developer uses a dynamic array as a FIFO queue and pops from the front by shifting all remaining elements left. Does doubling capacity make `dequeue` O(1) amortized? Propose an improvement.

**Question 6.** Why can shrinking immediately at the half threshold create a sequence of operations causing costly data copying? State the principle for choosing a shrink threshold to avoid oscillation.

**Question 7.** A binary heap uses a doubling dynamic array. Analyze the two cost components when inserting a value: **growing the buffer** and **restoring the heap invariant**. Conclude the worst-case insertion complexity.

**Question 8.** Use the potential function \(\Phi(n,c)=\max(0,2n-c)\) to compute the amortized cost when the array is full with \(n=c=8\) and one element needs to be appended.

### Suggested answers

1. Expansions occur at capacities 1→2, 2→4, 4→8, 8→16, and 16→32. Total old slots copied is \(1+2+4+8+16=31\); after 20 appends, size = 20 and capacity = 32.
2. One full buffer must copy many elements so it can take Θ(n). Yet across \(m\) appends, total copies are under \(2m\), so total work is O(m) and amortized cost is O(1). There is no contradiction because they measure **two different quantities**.
3. Total copies are \(1+2+\cdots+(m-1)=m(m-1)/2=\Theta(m^2)\); \(m\) appends still take Θ(m²) total time, corresponding to Θ(m) amortized per call.
4. Before the operation, size = capacity = 64. After expanding and appending: **size = 65**, **capacity = 128**, leaving **63 free slots**.
5. No. `dequeue` must still shift many elements if preserving order. Use a **circular buffer** with head/tail indices or an appropriate queue structure.
6. Removing one element can trigger shrinking, and adding it back can immediately trigger expansion; repeating causes many Θ(n) copies. Use two separated thresholds, such as expanding when full and shrinking when size ≤ one quarter of capacity.
7. Buffer expansion has O(1) amortized cost per insert; sifting up takes O(log n) in the worst case. Total heap insert cost is O(log n) **amortized**, while a single insert coinciding with expansion can take O(n) actual time.
8. Actual cost \(8+1=9\); before the operation \(\Phi=2(8)-8=8\); after the operation size = 9, capacity = 16 so \(\Phi'=18-16=2\). Amortized cost \(9+(2-8)=3\).

## Summary

**Exponential capacity growth** makes large copies increasingly sparse: across \(m\) appends, the total number of elements to copy is **O(m)**, because it is the sum of a **geometric series**. Adding the cost of writing each new element still yields Θ(m), equivalent to **Θ(1) amortized per append at the end**.

This guarantee comes with **reserved memory that can be Θ(n)** and **a single append can still be Θ(n)**. When choosing a dynamic array to implement stacks, queues, heaps, or hash tables, separately examine **invariants, dominant operations, allocation policy, and latency/memory requirements**.
