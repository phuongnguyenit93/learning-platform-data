# Dynamic Arrays, Spare Capacity, and Expansion Costs

> **Chapter:** Data Structures  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to how programs operate on operating systems, networks, databases, and real-world problems.

When writing `items.append(value)`, we often treat it as a simple operation: placing an element at the end of a list. Yet computer memory does not automatically expand a contiguous region indefinitely. If elements are stored in a memory region that is already full, the data structure must find a new region large enough, **copy or move the old elements**, and then append the new element. One append may be cheap, while another may take time proportional to the number of existing elements.

A **dynamic array** (or resizable array) solves this by separating **the number of elements in use** from **the allocated capacity**. It usually reserves empty slots in advance to avoid reallocating after every insertion. This seemingly small mechanism leads to a key idea in algorithm analysis: **amortized cost** — an individual operation may be expensive, yet a sequence of operations still has low total cost.

This lesson focuses on how dynamic arrays operate, analyzing capacity growth/shrinking, choosing growth factors, spare capacity, operations not guaranteed to be fast, and impacts on pointers, performance, operating systems, and real-world applications.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **fixed-size arrays**, **dynamic arrays**, **linked lists**, and the abstract view of a variable-length sequence.
2. Explain the meaning and invariants of `size`, `capacity`, active data region, and unused slot region.
3. Trace step-by-step `append` operations: writing into a free slot or allocating a larger region and moving data.
4. Correctly analyze the difference between **\(O(1)\) common-case/amortized** and **\(O(n)\) worst-case** cost for a single append.
5. Prove that total cost of appending n elements is \(O(n)\) when capacity grows by a constant multiplicative factor greater than 1, under appropriate assumptions.
6. Compare strategies for growing by **one slot**, **doubling**, **roughly 1.5x**, **pre-reserving**, and **shrinking when sparse**.
7. Understand the impact of expansion on **references/pointers/iterators**, memory contiguity, latency spikes, and RAM limits.
8. Choose suitable data structures and capacity configurations for tasks such as event collection, batch processing, queues, and data querying.

## 2. From Fixed Arrays to Dynamic Arrays

### 2.1. What Advantages Do Fixed Arrays Have?

In a **contiguous array**, elements of the same storage size or slots holding fixed-size references are placed by index. Under an addressable memory model, the position of element i can be determined from the starting address and the width of each slot:

\[
\operatorname{address}(i)
=\operatorname{base}+i\cdot w,
\]

where \(w\) is the size of each slot. Therefore, indexed access typically takes **\(O(1)\)** time in the RAM model when the index is valid. Contiguous memory also benefits **cache locality** during sequential traversal.

Drawback: a fixed allocation cannot automatically grow its slot count in place if other data follows it or the allocator cannot extend it. If the program needs more slots, it may have to **allocate a new region and transfer contents**.

### 2.2. What Does a Dynamic Array Add?

A dynamic array maintains a storage region with a **current capacity** and allows its **logical length** to grow or shrink. Conceptual model:

~~~text
size = 4, capacity = 8

Index:   0    1    2    3    4    5    6    7
       +----+----+----+----+----+----+----+----+
Value: | A  | B  | C  | D  |    |    |    |    |
       +----+----+----+----+----+----+----+----+
         \___________/      \_______________/
         4 active slots      4 spare capacity slots
~~~

- **`size` (logical length):** number of elements currently in the sequence; 4 in the example.
- **`capacity` (allocated capacity):** number of storage slots usable **without reallocating**; 8 in the example.
- **`capacity - size` (spare capacity):** number of empty positions reserved for future appends; 4 in the example.
- **Active region:** indices from `0` to `size-1`.
- **Spare region:** indices from `size` to `capacity-1`, **not valid elements of the sequence**.

A foundational invariant is:

\[
0\le\texttt{size}\le\texttt{capacity}.
\]

Only indices \(\;0\le i<\texttt{size}\;\) are valid for accessing elements in the sequence. Spare allocated space being empty does not mean an application is allowed to read a "pre-existing element" at position `size`.

### 2.3. A Dynamic Array Is Not a Linked List

| Property | Dynamic array | Singly linked list |
| --- | --- | --- |
| Storage layout | Contiguous slots per model | Multiple nodes linked by pointers |
| Access `i`-th element | \(O(1)\) | \(O(i)\) when walking from head |
| Append at end | Usually \(O(1)\) amortized with geometric growth | \(O(1)\) if maintaining tail pointer |
| Insert in middle | \(O(n)\) due to shifting elements | \(O(1)\) **once the insertion node position is known**; finding node is usually \(O(n)\) |
| Memory | Reserves some spare capacity; low per-slot metadata in model | Each node needs extra pointer/metadata |
| Cache locality | Usually good for sequential scans | Usually worse due to scattered nodes |
| Effect of expansion | May move the entire storage region | Adding a node does not move all existing nodes |

Do not conclude "linked lists are always fast to insert" while forgetting the **cost of finding the right node** and the **per-node memory allocation cost**. Nor should one conclude "dynamic arrays are always better" for every problem: front operations and stable-reference requirements may lead to another choice.

### 2.4. Data Types and Storage Slots

In C++ `std::vector<int>`, `int` elements are stored contiguously under the container's rules. In Python, `list` in common implementations is not an array of unboxed integers; it holds **references to objects**. Hence:

- A contiguous dynamic array of 64-bit integers may use roughly **8 bytes/raw data slot**, excluding metadata/allocator overhead.
- A Python `list` of n integers may have to hold **n references** plus memory for the integer objects, depending on creation and object sharing.
- For structures with large elements, **copying/moving elements** can cost vastly more than copying n pointers.

In complexity analysis, we usually treat moving one slot as constant cost; when measuring real performance, we must specify **what the element is** and **the actual move cost**.

## 3. Three Key Quantities: Size, Capacity, and Allocation Count

### 3.1. Representation Invariant

A dynamic array implementation may keep the fields:

~~~text
data      = memory region with capacity slots
size      = number of current elements
capacity  = number of allocated slots

Invariant:
  0 <= size <= capacity
  data[0 : size]  are valid elements, in sequence order
  data[size : capacity] is spare space, holding no logical elements
~~~

In languages with manual object management like C++, distinguish **allocated raw memory** from **constructed objects**. Spare slots may simply be unconstructed storage; they must not be read or destroyed as constructed elements.

After calling `append(x)`, if successful:

\[
\begin{aligned}
\texttt{size}_{\mathrm{new}}&=\texttt{size}_{\mathrm{old}}+1,\\
\texttt{data}_{\mathrm{new}}[i]&=\texttt{data}_{\mathrm{old}}[i]
\quad(0\le i<\texttt{size}_{\mathrm{old}}),\\
\texttt{data}_{\mathrm{new}}[\texttt{size}_{\mathrm{old}}]&=x.
\end{aligned}
\]

The physical memory region may change on expansion, but **logical value order** must be preserved.

### 3.2. Spare Capacity Is Not Lost Data

Suppose `size=5`, `capacity=8`. The three spare slots can be used for the next three appends without expanding. If the last two elements are deleted, `size=3` while `capacity` may **remain 8**. That is usually intentional: keeping the memory so subsequent appends do not reallocate.

Saying "the array has capacity 8" **does not mean** "the array currently has 8 elements." This mistake leads to reading uninitialized slots or counting items outside the sequence.

### 3.3. `capacity` May Not Be Publicly Exposed

An API may expose `len` without providing a stable `capacity`; even with memory-sizing tools, one cannot deduce exact spare slots without knowing object layout. For example:

- C++ `std::vector` provides `size()`, `capacity()`, and `reserve()`.
- Java `ArrayList` exposes `size()` and `ensureCapacity(...)`, but does not provide a standard `capacity()` method like `std::vector`.
- Python `list` exposes `len(...)`, but has **no guaranteed `capacity` attribute in the language interface**.

Thus simulation examples with `capacity=1,2,4,8,...` are **illustrative models with a chosen rule**, not claims that every library executes that exact capacity sequence.

## 4. How Does a Single Append Happen?

### 4.1. When Spare Capacity Remains

If `size < capacity`, the system already has room for the new element:

~~~text
Before: size=3, capacity=4
           [A][B][C][ ]

append(D):
           [A][B][C][D]

After:  size=4, capacity=4
~~~

The ideal operation consists of **writing the element into slot `size`** and **incrementing `size`**. Under the constant-cost slot model, time is **\(O(1)\)**, with no need to move earlier elements.

In reality, constructing the element, allocating referenced objects, exception checks, or synchronization can affect cost. However, the **array buffer** allocation itself does not need to change when spare slots remain.

### 4.2. When the Buffer Is Full

If `size == capacity`, appending requires a region with enough room. A common strategy is:

1. Compute new capacity, e.g., \(\max(1,2\cdot\texttt{capacity})\).
2. Request allocation of a new region with that capacity.
3. Copy/move existing elements to the new region in order.
4. Place the new element at the end of the active part.
5. Free the old region according to memory management rules.
6. Update the buffer reference, capacity, and size once the operation succeeds.

~~~text
Before: size=4, capacity=4
           [A][B][C][D]
                    |
                    | append(E)
                    v
Allocate new capacity=8:
           [A][B][C][D][E][ ][ ][ ]

After:  size=5, capacity=8
~~~

One expansion may need to **move 4 old elements** and write **1 new element**. With n old elements and constant-cost moves, the cost of an append that triggers expansion is **\(\Theta(n)\)**; hence **one must not say every append takes \(O(1)\) in the worst case**.

### 4.3. In-Place Expansion May Occur, But Cannot Be Relied Upon

Some allocators can extend a region in place when adjacent space is free, or implementations may reuse memory regions. However, dynamic array **performance guarantees** are analyzed under the case where **contents must be moved**. Do not rely on allocator luck to meet a real-time deadline.

If an allocation request fails, the program must handle **out-of-memory errors**, exceptions, or process termination policies. "A dynamic array can grow in theory" **does not mean** physical hardware has infinite RAM.

### 4.4. Step-by-Step Append Example

Suppose we initialize an empty array with `capacity=1`, and **double** whenever full. After each `append`:

| Append # | Size after | Capacity after | Expanded? | Old elements moved |
| ---: | ---: | ---: | --- | ---: |
| 1 | 1 | 1 | No | 0 |
| 2 | 2 | 2 | Yes, 1 → 2 | 1 |
| 3 | 3 | 4 | Yes, 2 → 4 | 2 |
| 4 | 4 | 4 | No | 0 |
| 5 | 5 | 8 | Yes, 4 → 8 | 4 |
| 6 | 6 | 8 | No | 0 |
| 7 | 7 | 8 | No | 0 |
| 8 | 8 | 8 | No | 0 |
| 9 | 9 | 16 | Yes, 8 → 16 | 8 |

Expansions become **progressively sparser in absolute append count**: once capacity grows from 8 to 16, many consecutive elements can be appended before the next expansion is needed. This is the source of good amortized cost.

## 5. Why Is Append Called O(1) Amortized?

### 5.1. Three Different Ways to Interpret Cost

When reading a statement "`append` is \(O(1)\)", ask **which case** the author means:

- **Best case:** a spare slot is available, only write the new element, so \(O(1)\) in the slot model.
- **Worst case of a single call:** the buffer is full, n old elements must be moved, so \(O(n)\).
- **Amortized cost across a sequence of appends:** with geometric capacity growth, **the total cost of n appends is \(O(n)\)**, so the average over the sequence of operations is \(O(1)\) **per append**.

**Amortized** differs from **expected**. Standard amortized proofs do not assume random append orders: they bound the **total cost of any sequence of operations of the analyzed kind**. Expected cost, by contrast, requires a probability model over inputs, hash functions, or random choices.

An append that triggers expansion can still take milliseconds on a large array, even though amortized cost is \(O(1)\). Thus **amortized cost does not guarantee per-call latency**, especially in real-time systems.

### 5.2. Proof via the Aggregate Method

Suppose an empty array starts with `capacity = 1`; only n appends are performed; capacity doubles when full; writing or moving **one slot** costs one unit.

There are **n writes of new elements**. Copying old elements only occurs at capacities:

\[
1,\ 2,\ 4,\ 8,\ldots,2^k,
\]

with the last capacity strictly less than n at the corresponding expansion. Total moves of old content:

\[
M(n)=1+2+4+\cdots+2^k<2n
\]

for n ≥ 2; for n = 0 or 1 no moves occur. Thus total cost in the model:

\[
T(n)\le n+M(n)<3n.
\]

At the same time, adding n elements requires at least n writes, so total cost is \(\Theta(n)\). Dividing by n operations (n > 0) yields **\(\Theta(1)\) amortized cost** for append.

This result does not say any single append costs at most 3. It says **the entire sequence of n appends**, including expensive expansion steps, takes fewer than roughly 3n operations in total under the simple model.

### 5.3. "Prepayment" Intuition (Accounting Method)

Imagine each append is charged **3 amortized cost units**, even though when spare slots exist only 1 unit is needed to write. The remainder is kept as **credit reserved for moving data when the array fills up**.

When an array grows from capacity C to 2C, C old elements must be moved. Since the previous expansion, there have been enough normal appends to save credit for those moves. Larger expansions are also farther apart in terms of newly added elements.

This is a **cost-accounting device in proofs**, not the program literally storing a coin wallet per element. Its meaning is: expensive operations cannot occur arbitrarily close together; cheap operations in between suffice to "pay" for them within the overall bound.

### 5.4. Proof via the Potential Method

To state it more precisely, with the doubling strategy and append-only operations, define:

\[
\Phi=\max(0,\ 2\cdot\texttt{size}-\texttt{capacity}).
\]

This potential function is non-negative, representing an amount of **prepaid cost** that grows as storage approaches full. The amortized cost of operation i is defined as:

\[
\widehat{c_i}
=c_i+\Phi_i-\Phi_{i-1},
\]

where \(c_i\) is the actual cost in slot writes/moves.

**Not-full case:** append writes 1 slot; size increases by 1, capacity unchanged. Potential increases by **at most 2**, so:

\[
\widehat c_i\le1+2=3.
\]

**Full case:** before append, `size = capacity = C`. Prior potential is \(\Phi_{\mathrm{old}}=C\). Expanding to 2C moves C slots and writes the new element; new size is C+1, so:

\[
\begin{aligned}
c_i &= C+1,\\
\Phi_{\mathrm{new}}
&=\max(0,\ 2(C+1)-2C)=2,\\
\widehat c_i
&=(C+1)+(2-C)=3.
\end{aligned}
\]

Hence every append has **amortized cost at most 3** in this model, even when an append has a huge actual cost \(C+1\). Summing over n operations:

\[
\sum_{i=1}^{n}c_i
=\sum_{i=1}^{n}\widehat c_i
+\Phi_0-\Phi_n
\le3n+\Phi_0.
\]

For an empty array with `capacity=1`, \(\Phi_0=0\) and \(\Phi_n\ge0\), implying total actual cost \(\le3n\). The potential method is also useful when analyzing other structures with occasional expensive operations, such as shrinking stacks, hash tables, and certain rebalancing strategies.

### 5.5. Conditions of the Amortized Result

The proof above **does not apply verbatim** to every API named `append`. It relies on:

1. A sequence of appends according to the model, starting from finite capacity.
2. When full, capacity increases according to the doubling rule.
3. Moving one slot has constant cost in the model.
4. No intervening operations break the strategy, such as forcing a shrink to exact size after every append.
5. The new region can be allocated and does not exceed representation size limits.

If elements are objects with copy/destructor costs proportional to internal data size, move cost cannot automatically be treated as 1 unit. If allocation encounters paging or lock contention, real latency can differ from the model. **Big-O proofs describe the chosen model**; benchmarks are needed to understand real environments.

## 6. Why Not Grow Capacity by Just One Slot Each Time?

### 6.1. Plus-One Strategy

Suppose we start with `capacity=0` and increase by exactly **1 slot** whenever full:

~~~text
Append 1: move 0 old slots
Append 2: move 1 old slot
Append 3: move 2 old slots
Append 4: move 3 old slots
...
Append n: move n-1 old slots
~~~

Total moves of old elements:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Adding n elements takes \(\Theta(n^2)\) work in the simple model, so amortized cost per append is \(\Theta(n)\) in sequence length. We minimize spare slots, but pay with **far too many allocations and copies**.

A strategy growing by **a fixed number of slots d** when full also has quadratic total copy cost of order \(\Theta(n^2/d)\) for fixed d and sufficiently large n, still \(\Theta(n^2)\) in n. That is why **additive fixed-step** growth is unsuitable as a general rule for dynamic arrays of unknown size.

### 6.2. Multiplicative Growth by Factor g > 1

Suppose capacity grows from C to roughly \(gC\), with constant **\(g>1\)**, rounded so it always increases by at least one slot. Expansions have capacities:

\[
C_0,\quad gC_0,\quad g^2C_0,\quad\ldots
\]

so the number of expansions to reach n elements is **\(O(\log_g n)\)**, instead of \(O(n)\) for single-slot growth. Total old slots moved forms a geometric series; for fixed g > 1:

\[
C_0+gC_0+g^2C_0+\cdots
=O\left(\frac{n}{g-1}\right)
=O(n).
\]

Therefore append still has **\(O(1)\) amortized** cost for fixed factor g, assuming constant slot-move cost. However, the **hidden constant** can differ significantly: the closer g is to 1, the more expansions and element moves tend to occur.

At small capacities, rounding rules like \(\lceil gC\rceil\), \(\lfloor gC\rfloor\), or `max(C+1,...)` can produce different growth sequences. Thus the geometric formula is an **asymptotic model**, not a rigid capacity table for every library.

### 6.3. Spare Capacity Trade-Off

Right after expanding from C slots to roughly gC and adding element C+1, there are roughly:

\[
\text{unused}\approx gC-(C+1)\approx(g-1)C.
\]

The fraction of unused slots over total capacity immediately after expansion is approximately:

\[
\frac{\text{unused}}{\text{capacity}}
\approx\frac{g-1}{g}.
\]

For example, **doubling** (\(g=2\)) can leave nearly **50% spare slots right after expansion**; growing by roughly **1.5x** can leave nearly **33%** in a similar situation. As size grows before the next expansion, the spare ratio shrinks toward 0.

This is the ratio of **slots within the allocated buffer**, not the percentage of total process RAM. Total RAM also includes element objects, allocator overhead, stack, code, OS memory, and other data.

### 6.4. Comparing Growth Policies

| Policy | Expansions up to n | Total old-slot moves in model | Spare capacity after expansion | Meaning |
| --- | --- | --- | --- | --- |
| Grow by 1 slot | \(\Theta(n)\) | \(\Theta(n^2)\) | Very little | Saves slots but far too much data movement |
| Grow by fixed d slots | \(\Theta(n/d)\) | \(\Theta(n^2/d)\) | At most ~d slots | Suitable only when n is bounded small or d tuned to workload |
| Multiply by ~1.5 | \(O(\log n)\) | \(O(n)\) | Present, less than 2x by ratio | Less spare RAM, usually more data moves |
| Multiply by 2 | \(O(\log n)\) | \(O(n)\) | Nearly half capacity right after expansion | Fewer expansions, larger spare space |
| Know n upfront and reserve ≥ n | Potentially zero expansions while appending n items | No expansion moves after reserve | Depends on forecast accuracy | Good when final size is reliably known |

No single growth factor is optimal for every language or workload. The growth factor affects **expansion latency**, **retained RAM**, **temporary peak RAM**, and **allocator cost**. Many libraries also use size- or platform-dependent rules rather than a single fixed g.

### 6.5. Peak Memory During Reallocation

Before freeing the old region, it may be necessary to hold **both the old and new regions** simultaneously for a period. If the old region has C slots and the new region has roughly gC slots, counting slot storage alone, the temporary peak can reach:

\[
(1+g)C\cdot w\ \text{bytes},
\]

where w is the slot size. With g = 2, this corresponds to **3C slots** existing simultaneously, excluding metadata and other working memory.

Not every allocator has this exact peak: some cases can extend in place or handle buffer transfers differently. Still, when running on **tight-RAM** devices, having enough RAM for the final buffer **does not guarantee** enough RAM at the moment of reallocation.

## 7. Deleting Elements and Shrinking: Wrong Policies Cause Thrashing

### 7.1. Popping the End Usually Does Not Need Immediate Shrinking

Suppose `size=5`, `capacity=8`. On `pop_back`, a sensible policy destroys/removes the last element, reduces size to 4, and **keeps capacity=8**. In the constant-cost slot and destructor model, `pop_back` is **\(O(1)\)**, without moving preceding elements.

However, if the program enforces `capacity == size` after every deletion, it may reallocate a smaller region and move all remaining elements; `pop_back` is then no longer cheap.

### 7.2. Shrinking Too Early Causes Thrashing

A problematic rule: **double when full, halve when size drops to half of capacity**. Consider state `size=2, capacity=2`:

~~~text
append(x): array full → grow 2 → 4, size becomes 3, move 2 slots.
pop():     size 3 → 2, hits half-of-4 threshold → shrink 4 → 2,
           may have to move 2 slots.
append(x): grow 2 → 4 again, move 2 slots.
pop():     shrink 4 → 2 again, move 2 slots.
...
~~~

Just alternating two operations can trigger **continuous allocation and copying**. With large buffers, every single operation can cause \(\Theta(n)\) work, destroying the expected amortized benefit.

### 7.3. Creating a Gap Between Growth and Shrink Thresholds

An illustrative strategy:

- **Grow:** when appending while `size == capacity`, double capacity.
- **Shrink:** after deletion, only when \(\texttt{size}\le\texttt{capacity}/4\), halve capacity, without dropping below a minimum capacity.

After shrinking from C slots to C/2 slots when size is roughly C/4, the new buffer is **only about half full**. Triggering another expansion requires substantial appends; triggering another shrink requires substantial deletions. Separating the two thresholds creates **hysteresis** and prevents thrashing from a few alternating append/pop calls.

In the standard dynamic stack model that doubles when full and halves when down to one-quarter, one can prove that a sequence of m append/pop operations has **total cost \(O(m)\)** under standard slot and allocation assumptions; i.e., each operation has **\(O(1)\) amortized cost**. The proof can use a potential function depending on array fullness; do not take the "append-only" proof from Section 5 and blindly apply it to every shrinking policy.

### 7.4. Shrinking May Also Be Unnecessary

In many applications, after deleting data, the array soon fills again. Retaining capacity can be better than shrinking immediately. When the structure is known to be lightly used going forward, the application can **proactively release excess space**, but should check whether the API guarantees actual reduction or treats it merely as an **optimization request**.

For instance, in C++ `std::vector::shrink_to_fit()` is only a **non-binding shrink request**; the library is not required to reduce capacity. In garbage-collected languages, dropping a reference to a memory region likewise does not guarantee **RAM is immediately returned to the OS**. Distinguish reusability within the process from RAM observed by the operating system.

## 8. Complexity Table of Dynamic Array Operations

To understand dynamic arrays, do not just memorize "append \(O(1)\)". **Indexed access** and **insert/delete operations** matter as well.

| Operation | Typical time in model | Cases requiring attention | Reason |
| --- | --- | --- | --- |
| Read/write valid `a[i]` | \(O(1)\) | Bounds checking; element cost may not be constant | Direct slot location calculation |
| Read `size`, `capacity` if exposed | \(O(1)\) | Not all APIs expose capacity | Metadata fields |
| `append(x)` | \(O(1)\) **amortized** with geometric growth | \(O(n)\) when n elements must move | Occasional expansion |
| `pop_back()` without shrinking | \(O(1)\) | Destructor/GC may add cost | Drop last slot and decrement size |
| `pop_back()` with proper shrinking | \(O(1)\) **amortized** in proven policy | \(O(n)\) on shrink step | Moving elements when changing buffer |
| Insert at front | \(O(n)\) | Even when capacity remains | Shift n elements right |
| Insert at position i | \(O(n-i)\) when no expansion needed | Can be \(O(n)\) due to expansion | Shift suffix |
| Delete at position i | \(O(n-i-1)\) when no shrink occurs | Can be \(O(n)\) due to shrinking | Shift suffix left |
| Clear all contents | Typically \(O(n)\) if elements need destruction | Capacity retention/release policies vary | Destroy or drop references |
| Traverse n elements | \(O(n)\) | Per-element processing cost adds up | Must access n slots |
| Search unindexed value | \(O(n)\) worst case | Stops early if value found | Sequential inspection |
| Sort | Depends on algorithm and library | Not a primitive dynamic array operation | Comparisons and swaps/moves |
| `reserve(k)` if supported | \(O(n)\) when reallocation occurs | May be no-op if k ≤ capacity | Moves current elements |

Bounds in the table assume **constant cost per slot read/write/move** and ignore special per-element costs. In practice, **allocation, destructors, copy/move operations, and exception handling** may add cost.

### 8.1. Why Is Front Insertion Still O(n) Even with Spare Space?

Suppose:

~~~text
Before: [A][B][C][ ][ ]   size=3, capacity=5
Insert X at index 0:
        [X][A][B][C][ ]   size=4, capacity=5
~~~

To preserve the logical order of A, B, and C, existing elements must shift right. There are 3 elements to move. Inserting at position i of an array of length n requires shifting \(\;n-i\;\) elements. If i = 0, that is n elements; if i = n (appending at the end), there is no suffix to shift.

Thus:

- Dynamic arrays fit when **random access**, sequential traversal, and **appending at the end** are primary operations.
- If **inserting/deleting at the front** happens continually, consider a **deque**, **circular buffer**, or dedicated queue.
- If middle insertions are frequent, reconsider the data model and insertion points; a linked list helps only when the node position is already held, while indexed access is not fast.

### 8.2. Space Complexity and Initializing from n Elements

If the structure must store n elements in a contiguous region, at least n data slots are needed for storage. With geometric growth factor g, capacity is typically of the same order as size once populated, so **slot allocation space is \(O(n)\)**. Unused capacity is also \(O(n)\) in the worst case, though the average ratio can be lower.

If one million elements must be added and the **final size is known upfront**, allocating a sufficiently large buffer initially can avoid expansions. However, that can be a **memory trade-off** if overestimated or if many arrays are reserved simultaneously while lightly used.

### 8.3. Do Not Confuse `append` with Concatenating Two Arrays

`append(x)` adds **one element**. Appending a sequence of k elements at the end (e.g., `extend` in Python) must process at least k elements, so the entire operation cannot be called \(O(1)\) if k grows with input. With a sound allocation strategy, **\(O(k)\) amortized time for k added elements** can be achieved, plus expansion cost when needed.

If concatenating two strings or arrays by **creating a fresh copy of the whole object on every loop iteration**, total cost can grow quadratically. Distinguish "appending into a structure with spare capacity" from "creating a brand-new sequence object and copying everything."

## 9. Simulating a Dynamic Array in Python to Observe Costs

### 9.1. Goal of the Simulator

Python already has `list`, but observing its internal resizing externally is implementation-dependent. For learning algorithms, we can build our **own dynamic array model** using a list acting as the allocated slot buffer.

The following model tracks:

- `_slots`: sequence whose length equals capacity; indices below size are valid elements.
- `_size`: number of elements currently belonging to the array.
- `_copies`: **number of old-slot moves caused by capacity growth**, as an illustrative cost unit.
- `_resizes`: number of buffer reallocations.

We use a dedicated sentinel `_EMPTY` for unused slots. That way `None` can be a **valid element**, not confused with an empty slot. This is a **learning simulator**, not a high-performance dynamic array implementation in Python; Python's underlying list still has its own overhead.

### 9.2. Simple Implementation

~~~python
_EMPTY = object()


class DynamicArray:
    def __init__(self, initial_capacity: int = 1):
        if initial_capacity < 1:
            raise ValueError("initial_capacity must be >= 1")

        self._slots = [_EMPTY] * initial_capacity
        self._size = 0
        self._copies = 0
        self._resizes = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._slots)

    @property
    def copies(self) -> int:
        return self._copies

    @property
    def resizes(self) -> int:
        return self._resizes

    def _grow_to(self, new_capacity: int) -> None:
        if new_capacity < self._size:
            raise ValueError("New capacity is insufficient")
        if new_capacity == self.capacity:
            return

        new_slots = [_EMPTY] * new_capacity
        for i in range(self._size):
            new_slots[i] = self._slots[i]
            self._copies += 1

        self._slots = new_slots
        self._resizes += 1

    def reserve(self, requested_capacity: int) -> None:
        if requested_capacity > self.capacity:
            self._grow_to(requested_capacity)

    def append(self, value) -> None:
        if self._size == self.capacity:
            self._grow_to(2 * self.capacity)

        self._slots[self._size] = value
        self._size += 1

    def get(self, index: int):
        if not (0 <= index < self._size):
            raise IndexError("Index out of data bounds")
        return self._slots[index]

    def pop(self):
        if self._size == 0:
            raise IndexError("Cannot pop empty array")
        self._size -= 1
        value = self._slots[self._size]
        self._slots[self._size] = _EMPTY
        return value

    def to_list(self) -> list:
        return self._slots[:self._size]


arr = DynamicArray()
for number in range(9):
    arr.append(number)

assert arr.size == 9
assert arr.capacity == 16
assert arr.copies == 1 + 2 + 4 + 8
assert arr.resizes == 4
assert arr.to_list() == list(range(9))

arr.append(None)
assert arr.get(9) is None
assert arr.pop() is None
assert arr.capacity == 16  # Pop does not automatically shrink capacity.
~~~

The code sets `_slots` to a `list` of fixed length per growth step. It **clearly simulates creating a new buffer and moving slots**; it does not represent the actual capacity growth function of Python's `list.append`. The `copies` counter only counts reference moves in the model, not CPU bytes copied or execution time.

### 9.3. Checking Invariants at Each Step

To monitor costs and spare space:

~~~python
def demo_growth(limit: int = 20) -> None:
    arr = DynamicArray()
    print("append", "size", "capacity", "copies", "resizes")

    for i in range(limit):
        arr.append(i)
        assert 0 <= arr.size <= arr.capacity
        assert arr.to_list() == list(range(i + 1))
        print(i + 1, arr.size, arr.capacity, arr.copies, arr.resizes)


demo_growth(9)
~~~

Observe milestones `size=2,3,5,9,17` to see the array expand when a new element has no room. For `limit=n`, the simulator starting at capacity 1 and doubling has total copies before n elements are added **strictly less than 2n**.

### 9.4. Adding Reserve to Reduce Moves

~~~python
normal = DynamicArray()
reserved = DynamicArray()
reserved.reserve(1_000)

for value in range(1_000):
    normal.append(value)
    reserved.append(value)

assert normal.to_list() == reserved.to_list()
assert reserved.size == 1_000
assert reserved.capacity == 1_000
assert reserved.copies == 0
assert normal.copies > 0
~~~

The model allocated all 1,000 slots before appending, so **no stored elements had to be moved** across 1,000 appends. Of course, **initially allocating 1,000 slots** still has time and RAM cost; the `copies` counter does not measure allocation cost, so do not interpret `copies=0` as meaning `reserve` is completely free.

### 9.5. Limitations of the Simulation

In real programs:

- Allocation can fail or create other temporary regions.
- Elements may require copy/move/destructor calls, not just reference assignment.
- Memory addresses can change; references/iterators follow specific rules.
- Python's underlying `list` has its own allocator and metadata, not an absolutely "raw" slot buffer.
- Performance depends on CPU, cache, GC, hardware, and data size.

Therefore this model is good for **proving and counting moves under a doubling policy**, but should not be benchmarked to extrapolate performance of `std::vector` or `ArrayList`.

## 10. Pre-Reserving: When Beneficial, When Wasteful?

### 10.1. Basic Semantics

A `reserve(k)` operation usually requests that the container have room for **at least k elements** without reallocating while appending up to that threshold. For a typical API:

- If k ≤ current capacity, no growth is needed.
- If k > current capacity, a new region may be allocated and existing elements moved.
- **Reserve does not change size**; it only prepares capacity.
- The new slots are **spare**, not to be treated as valid elements.

In C++ `std::vector`, `reserve(k)` has container-specific rules regarding capacity, exceptions, and iterator invalidation. In Java/Python, APIs differ; do not assume every dynamic sequence has the same `reserve` method.

### 10.2. Why Does Pre-Reserving Improve Latency?

If you know for sure you will read n records into a vector, preparing capacity ≥ n upfront avoids multiple expansions during appends. Typical benefits include:

- Fewer allocator calls.
- Fewer elements moved due to expansion.
- Fewer **latency spikes** while collecting data.
- Stable storage addresses **after reserve**, provided no operation triggers reallocation.

However, reserving can **raise peak RAM upfront**, even if much of the data is never added. With hundreds of thousands of small vectors, over-estimating by a few hundred slots per vector can cause substantial waste.

### 10.3. Estimating the Break-Even Point

Suppose not reserving results in a total of m elements moved, each move costing on average \(c_m\). Initial reserving incurs an additional allocation or initialization cost \(c_r\) compared to the standard strategy. Modeled benefit:

\[
\Delta T \approx m\,c_m - c_r.
\]

If \(\Delta T>0\) and RAM budget allows, reserving may be worthwhile. However, \(c_m\) varies with element type, cache, and system; reserving early also carries the cost of holding memory longer. This is a **decision model**, not a pre-measured formula for every environment.

### 10.4. Repeatedly Reserving Small Increments Can Break Amortization

A subtle C++ bug: calling `reserve(size()+1)` **before every `push_back`**. If each request exceeds current capacity by exactly one slot, `reserve` may force the vector to expand by **exactly one slot**, defeating the container's geometric growth strategy and turning total copy cost quadratic in the worst case.

~~~cpp
// Example you should NOT apply on every append:
std::vector<int> bad;
for (int i = 0; i < n; ++i) {
    bad.reserve(bad.size() + 1);
    bad.push_back(i);
}

// Better if n is known:
std::vector<int> good;
good.reserve(n);
for (int i = 0; i < n; ++i) {
    good.push_back(i);
}
~~~

If n is unknown, it is usually best to **let the container grow capacity automatically** per its implementation policy rather than forcing repeated small-step reserves. A single reserve with a reasonable estimate can help; overly frequent reserves can backfire.

## 11. C++, Python, and Java: Same Idea, Different API Contracts

### 11.1. C++ `std::vector`: Size, Capacity, and Reserve

`std::vector<T>` is a classic example of a dynamic array storing contiguous `T` elements. Elements are indexed from 0 to `size()-1`; `capacity()` is the number of elements the current allocation can hold before needing reallocation.

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> values;
    values.reserve(10);

    assert(values.size() == 0);
    assert(values.capacity() >= 10);

    for (int i = 0; i < 10; ++i) {
        values.push_back(i);
    }

    assert(values.size() == 10);
    assert(values.capacity() >= 10);
    assert(values[0] == 0);
    assert(values[9] == 9);

    values.pop_back();
    assert(values.size() == 9);
}
~~~

Do not write `assert(values.capacity() == 10)` after `reserve(10)` as a portable expectation across implementations: the contract guarantees **at least** the requested capacity. Likewise, the language standard **does not require every `std::vector` to use a growth factor of exactly 2**.

**Distinguish `reserve` from `resize`:**

- `reserve(100)`: prepares capacity of at least 100, **does not add 100 elements**.
- `resize(100)`: changes **size to 100**; may construct or destroy elements to reach that count.

~~~cpp
std::vector<int> a;
a.reserve(100);
assert(a.size() == 0);

a.resize(3);
assert(a.size() == 3);
assert(a[0] == 0);  // new ints are value-initialized to 0.
~~~

Never access `a[50]` after `reserve(100)` if size is still 3. Reading or writing out of valid element bounds via `operator[]` can be **undefined behavior** under C++ rules; `at(50)` performs bounds checking and throws `std::out_of_range`.

### 11.2. References, Pointers, and Iterators Can Be Invalidated

When `std::vector` undergoes **reallocation**, the old storage is replaced. **Pointers, references, and iterators** to old elements are **invalidated**. Although logical data remains intact, physical locations may change.

~~~cpp
#include <vector>

void example() {
    std::vector<int> values = {10, 20};

    // Requested reserve exceeds current capacity.
    const auto previous_capacity = values.capacity();
    int* old_address = &values[0];
    values.reserve(previous_capacity + 1);

    // Do not dereference old_address here: reallocation has occurred.
    // Re-acquire the location from the vector after reserve.
    int* current_address = &values[0];
    // old_address is intentionally NOT reused after reallocation.
    (void)current_address;
}
~~~

In the example, `reserve(previous_capacity + 1)` exceeds the old capacity and thus must reallocate if the call succeeds. At that point, **never access the old region via `old_address`**; that pointer is no longer valid. Do not attempt to verify by comparing old and new addresses or dereferencing old pointers: behavior must follow the container contract, not lucky observation.

Key `std::vector` rules to remember:

- `push_back` **with reallocation**: invalidates all iterators, pointers, and references to elements, including the `end()` iterator.
- `push_back` **without reallocation**: iterators/references to existing elements remain valid, but the **old `end()` iterator is invalidated**.
- `insert` in the middle, even without reallocation, can invalidate iterators/references **at and after the insertion point** per contract.
- `erase` invalidates iterators/references **at and after the erased position** per the corresponding rules.

If a program holds a reference to an element and calls a function that may grow the vector, review that reference's lifetime. This is a **memory safety** issue, not just an \(O(n)\) cost issue.

### 11.3. Exception Safety and Element Types

When a vector of objects grows, elements may be **moved** or **copied** to the new region. For types with user-defined copy/move constructors, transferring elements can take time, allocate memory, or throw exceptions. Exception-safety guarantees depend on the operation, properties of T, and container semantics.

Therefore:

- Do not assume `std::vector<T>` **always memcpys all bytes** for every T.
- Do not manually use `memcpy` to move arbitrary C++ objects.
- For throwing APIs, know the container's state after failure and caller obligations.
- Consider `emplace_back` to construct elements in place in some cases, though it **does not eliminate the cost of moving old elements upon reallocation**.

For real-time processing or allocation-sensitive components, measure and control operations that can allocate new regions, rather than treating amortized bounds as absolute response-time commitments.

### 11.4. Python `list`: Used as a Dynamic Array Without Assuming Internal Rules

In Python:

~~~python
values = []
for x in range(5):
    values.append(x)

assert len(values) == 5
assert values[3] == 3
assert values.pop() == 4
values.insert(0, 99)
assert values == [99, 0, 1, 2, 3]
~~~

A `list` supports efficient indexed access, fast appends in standard implementations, and middle insertions/deletions typically shift references. However:

- **There is no standard `list.capacity` or `list.reserve` API.**
- CPython's **over-allocation** rule is an implementation detail and may change across versions; it is not a guarantee that capacity always doubles.
- Measurements like `sys.getsizeof(list_obj)` are not "the total bytes of the entire referenced object graph."
- Python `list` holds **references to objects**. Reallocating the reference array **does not mean referenced objects change identity**.
- However, **index positions** can change upon insertion or deletion. An algorithm storing "the element at index 3" cannot assume that index still refers to the same element after a front insertion.

For queues performing many `pop(0)` calls, front deletion from a `list` must shift remaining elements. Using `collections.deque` is usually better when appending/popping at **both ends**. That does not make `deque` a universal replacement: random indexed access near the middle does not have the same \(O(1)\) characteristic as `list`.

### 11.5. Java `ArrayList`: Capacity Is an Internal Detail

~~~java
import java.util.ArrayList;

public class Example {
    public static void main(String[] args) {
        ArrayList<String> names = new ArrayList<>();
        names.ensureCapacity(100);

        names.add("An");
        names.add("Binh");
        System.out.println(names.size()); // 2, not 100.

        names.trimToSize(); // Request shrinking storage to current size.
    }
}
~~~

`ArrayList` is a list backed by a resizable array. `ensureCapacity` can reduce expansions when the element count is known, but **does not alter logical element count**. Internal growth strategy and overhead depend on the JVM version/implementation; do not assume a fixed growth factor as a universal contract.

Java `ArrayList` is also not automatically synchronized for concurrent updates. *Fail-fast* iterators typically detect certain structural modifications and throw `ConcurrentModificationException`, but this **is not a concurrency safety mechanism**; proper synchronization or concurrent structures are needed for multi-threaded access.

### 11.6. Lessons from Differences Across Three Languages

| Criterion | C++ `std::vector` | Python `list` | Java `ArrayList` |
| --- | --- | --- | --- |
| Read size | `size()` | `len(x)` | `size()` |
| Read standard capacity | `capacity()` | No standard API | No standard `capacity()` API |
| Prepare capacity | `reserve(k)` | No standard `reserve` | `ensureCapacity(k)` |
| Append at end | `push_back`/`emplace_back` | `append` | `add` |
| Change logical count | `resize` | Append/delete/slice and corresponding ops | Add/remove/clear and corresponding ops |
| Storage | Contiguous T elements, except specializations per contract | Object references in common implementations | Object references |
| Standardized growth factor | No specific mandatory factor | Implementation-dependent | Implementation-dependent |
| Expansion hazard | Invalidates pointers/iterators/references per contract | No raw buffer pointers in normal Python API; indices shift on insert/delete | Iterators and concurrent updates must follow rules |

**Conceptually similar type names do not guarantee identical behavior at API, memory, and concurrency boundaries.** When choosing a data structure, read the contract of the actual library version in use.

## 12. Dynamic Arrays from an OS and Hardware Perspective

### 12.1. Contiguous Regions Aid Sequential Access

In a loop:

~~~cpp
long long total = 0;
for (int x : values) {
    total += x;
}
~~~

If `values` is `std::vector<int>`, values are typically traversed in contiguous storage order. CPU and caches can exploit **spatial locality**: a cache line holds multiple adjacent elements, reducing memory fetches.

However, element size, access pattern, vectorization rules, cache levels, and branch behavior all affect actual runtime. Do not claim "dynamic arrays are always X times faster than linked lists" without measuring on the specific workload.

### 12.2. Allocation, Heap, and Fragmentation

A program with many large dynamic arrays may:

- Request and free many memory blocks on the **heap**.
- Create many **scattered blocks**, causing fragmentation or making large contiguous requests harder to satisfy.
- Increase **peak memory** when copying old buffers to new ones.
- Trigger activity in the allocator, OS, or memory manager.

A dynamic array only needs contiguous slots in **virtual address space**; the OS may map it onto non-contiguous physical memory pages. Thus "contiguous array" should not be misunderstood as requiring all bytes to lie contiguously in physical RAM.

### 12.3. Virtual Memory Does Not Eliminate Resource Limits

In an OS with **virtual memory**, programs operate on virtual address ranges and the OS manages mappings to RAM or other storage. However:

- Address space has limits.
- Allocators can still reject large requests.
- Heavy paging/swapping can drastically increase latency.
- Runtime or container memory management may impose quotas lower than total machine RAM.

A 2 GiB buffer may be allocatable on a machine with sufficient address space, yet **accessing it all is not guaranteed to meet real-time bounds**. For large datasets, chunked arrays, streaming, or out-of-core structures are sometimes preferable to continuously growing a single huge buffer.

### 12.4. Cache Locality and Pointer-Chasing

Dynamic arrays generally favor loops like:

~~~text
for i = 0..n-1:
    read data[i]
~~~

With linked lists, each node holds a pointer to the next node; the next node's address is usually only known after reading the current node, creating **pointer-chasing** chains that are hard to prefetch. This is why an array-based algorithm is sometimes substantially faster even when both approaches have \(O(n)\) Big-O complexity.

Yet when array elements are **references to scattered objects**, locality benefits can be weaker than for a contiguous array of integers or small structs. Distinguish **contiguity of reference slots** from **contiguity of data within referenced objects**.

### 12.5. Peak Memory When Processing a Large Batch

Suppose a process receives one million records sequentially and keeps them all in a vector:

- If the count is known accurately, reserving avoids expansions during ingestion.
- If record count is unpredictable, geometric growth bounds total data movement well.
- If records are very large, consider storing **references/handles** or separating fixed-size metadata from variable-length payloads.
- If the batch exceeds RAM, processing in **chunks** or flushing early to disk may outperform expanding a single array.

The best choice depends on requirements: if random access over all data is needed, pure streaming may not suffice; if only aggregation is needed, keeping every record is unnecessary.

## 13. Risks Invisible to Big-O Alone

### 13.1. Reference Invalidation Upon Growth

A dynamic array preserves **logical element values and order** when expanding, but can change **memory buffer locations**. In C++, continuing to use a pointer or reference obtained from a vector before reallocation can cause severe bugs:

~~~cpp
std::vector<int> values = {10, 20, 30};
int& ref = values[0];

// If push_back causes the vector to reallocate:
// values.push_back(40);
// std::cout << ref;  // UNSAFE if ref has been invalidated.
~~~

One way to avoid this bug is to store **indices**, then re-access the container after expansion while the index remains in range. Remember, however, that **inserting/deleting earlier positions changes what an index refers to**. Indices remain stable only under append-only growth without deletions/insertions shifting earlier slots or other reordering.

If stable handles are needed independently of element shifts, strategies include storing objects separately with smart pointers, persistent identifiers, ID→object lookup maps, or containers with appropriate reference-stability guarantees. Each option carries different memory and lookup costs.

### 13.2. No Automatic Multi-Thread Synchronization

Standard dynamic array containers **do not automatically make concurrent updates safe**. If one thread iterates over elements while another appends and triggers vector reallocation, the reader may observe stale references or encounter a data race. In C++, an unsynchronized data race on shared memory can cause **undefined behavior**.

Therefore, determine:

- Who owns the buffer?
- Are there concurrent reads/writes or multiple writers?
- What is the synchronization mechanism: mutex, single-thread ownership, immutable snapshots, or a dedicated concurrent structure?
- Are references to elements passed across asynchronous tasks?

Do not infer from `push_back` being \(O(1)\) amortized that multiple threads can call it concurrently and safely. **Time complexity** and **concurrency safety** are separate guarantees.

### 13.3. Size Overflow When Doubling

If `capacity` is represented by a bounded integer type, `2 * capacity` can overflow. A high-quality implementation must:

1. Check the maximum allowed element count per allocator/container.
2. Verify that multiplication or addition for capacity computation does not overflow.
3. Never allocate a region smaller than `size+1` due to arithmetic overflow.
4. Report an error or select a different growth rule if the request cannot be met.

In C++, `std::vector::max_size()` indicates the container's theoretical limit per the allocator, though it **does not guarantee the system has enough RAM** to reach that limit. In Python, integers have arbitrary precision, yet lists remain bound by runtime/OS memory and size limits.

### 13.4. Move Operations Can Throw Exceptions

When expanding a vector of objects, copy/move constructors can fail. An implementation must decide how to maintain **internal consistency** if transfer fails partway through. Standard libraries specify exception-safety guarantees per operation under specific conditions; one cannot assume every operation always has the strong guarantee for every T.

In custom implementations, a safe pattern is to **prepare the new buffer and move/construct according to error-handling rules**, committing the new buffer only once the operation completes per contract. If it fails, avoid resource leaks or leaving `size` inconsistent with actual contents.

### 13.5. Security of Deleted Data

`pop` reduces **logical size** but does not mean bytes in the old region are **securely wiped**. In Python, dropping a reference allows the object to be freed if no other references remain, yet does not promise physical memory bytes are immediately overwritten. In C++, destroying an object likewise does not automatically wipe traces of sensitive data.

If using a dynamic array to store encryption keys, tokens, or passwords, use **platform-appropriate secret management and secure-wiping mechanisms** rather than calling `clear` or `shrink_to_fit` and assuming data has vanished from RAM.

### 13.6. Real-Time Latency and Capacity Provisioning

In audio processing, control systems, or systems with strict deadlines, an append triggering allocation can cause **latency to exceed thresholds**, even if overall throughput is high. Approaches include:

- Pre-allocating or reserving during an initialization phase.
- Using **bounded** buffers with explicit capacity limits.
- Defining full-buffer policies: reject, spill to secondary storage, block, or drop per specification.
- Avoiding allocations on latency-critical paths.

Never call an approach "real-time" solely because of \(O(1)\) amortized cost; **worst-case time bounds** or operational evidence meeting deadlines are required.

## 14. Choosing a Dynamic Array or Another Structure for Real Problems

### 14.1. Collecting Events for Batch Processing

A service ingesting events and processing them in batches might append records to a buffer. If batches typically hold a few thousand records and an upper bound is known, a dynamic array with **appropriate `reserve`** reduces expansions and aids sequential iteration.

However, if arrival rate exceeds processing rate, the array can grow until RAM is exhausted. In that case, **backpressure**, capacity limits, batch flushing, or durable out-of-process queues are required. A dynamic array only solves **slot buffer management**, not load regulation.

### 14.2. FIFO Queues: Do Not Repeatedly Delete from the Front of an Array

A queue requires:

~~~text
enqueue(x) → append at back
dequeue()  → remove element at front
~~~

If `dequeue()` is implemented by deleting `a[0]` and shifting all remaining elements, one dequeue can take \(O(n)\). With a large number of operations Q, total shifting time can become very high.

A **deque (double-ended queue)** or **circular buffer** is usually more suitable. In a circular buffer:

- Maintain `head` as the front index and `size` as the element count.
- Physical position of logical element i is \((\texttt{head}+i)\bmod\texttt{capacity}\).
- Back append / front removal can be \(O(1)\) while space remains without shifting everything.

A **fixed-capacity** circular buffer offers more predictable latency but requires a **policy when full**. A dynamic deque or expanding circular buffer may still allocate in bursts; do not claim every version has worst-case \(O(1)\) for every operation.

### 14.3. Systems with Frequent Indexed Queries

If a problem frequently needs `items[i]` at arbitrary positions, a dynamic array is a natural fit. It provides \(O(1)\) indexed access in the model and typically good locality.

Examples:

- Learner score lists needing lookups by position.
- Coordinate vectors or components of a mathematical structure.
- Intermediate buffers in sorting, binary search, or dynamic programming.
- Query result lists loaded into RAM for repeated passes.

For very large numerical datasets, a **typed array** can save memory over an array of object references. Conversely, if lengths and element types change frequently, a general dynamic array API can be more flexible.

### 14.4. Key Sets Requiring Membership Checks

If frequently asking "is value x in the set?", scanning a dynamic array takes \(O(n)\) worst case. For many queries, a **hash set** can be better, trading RAM and structure maintenance costs.

If data is sorted and rarely updated, **binary search** on a dynamic array returns answers in \(O(\log n)\) while keeping contiguous storage benefits. Yet maintaining sorted order upon new insertions may cost \(O(n)\) due to shifting.

Depending on the problem, an unordered set favors hash sets; a system needing range queries favors trees or ordered index structures.

### 14.5. Fetching Data from a Database

When reading many rows from a database into an in-application list:

- If `SELECT` returns an unknown count, appending to a dynamic array is convenient.
- If the count is reliably known beforehand, reserving can reduce expansion cost where supported.
- If each row is processed once and discarded, an **iterator/streaming cursor** can drastically reduce RAM compared to holding the entire list.
- If the list is reused across multiple computations, keeping an array can save I/O queries.
- Account for **sensitive data**, snapshots, and consistency when queries run concurrently with updates.

A SQL query without `ORDER BY` generally does not guarantee row order. If the dynamic array algorithm relies on read order, establish an explicit **sort rule** or input order definition.

### 14.6. Packet and Network Buffers

A network receive buffer may grow with incoming bytes, but:

- External data may be untrusted; never allow a header declaring an enormous length to force excessive allocation.
- A **maximum message size limit** may be needed before reserving.
- Large messages may be **processed in chunks** rather than appended into one contiguous array.
- Expanding right when receiving a critical packet can spike latency or fail under high load.

This shows dynamic array choices must integrate **resource limits and input validation**, not just algorithmic complexity.

### 14.7. Quick Selection Table by Need

| Primary need | Structure to consider | Why |
| --- | --- | --- |
| Indexed access, frequent end appends | Dynamic array | \(O(1)\) indexing, \(O(1)\) amortized append |
| Frequent add/remove at both ends | Deque / circular buffer | Avoids shifting entire array like front deletion |
| Known max elements, strict deadlines | Fixed array / buffer | Avoids unexpected allocation; requires full policy |
| Frequent key membership queries | Hash set / map | Fast average/expected lookup per model |
| Sorted data, ordered queries | Array + binary search or tree | Optimized per read/write ratio |
| Small collection, simplicity and locality needed | Dynamic array | Low metadata, efficient iteration |
| Frequent insert/delete at known node positions | Linked list with suitable iterators | Avoids suffix shifting; trades off indexed access |
| Data too large for RAM | Streaming / chunked / external-memory | Reduces peak RAM, trades access/I/O cost |

Do not choose based on a single row in the table. Define n, operation ratios, RAM limits, element types, concurrency, and API constraints before deciding.

## 15. Measuring Dynamic Array Costs: Count Operations First, Benchmark Second

### 15.1. What to Measure?

At least four quantities should be separated:

1. **Number of added elements n:** total workload.
2. **Number of reallocations:** how many times the buffer was replaced.
3. **Number of slots moved due to expansion:** hidden work behind `append`.
4. **Actual time/RAM:** depends on runtime, allocator, hardware, and element type.

Two solutions may move the exact same number of slots yet take different times if one moves large objects and the other moves pointers. Conversely, fewer reallocations may retain excessive spare RAM.

### 15.2. Verifying Geometric Growth on the Model

~~~python
def verify_geometric_growth(n: int) -> tuple[int, int]:
    arr = DynamicArray(initial_capacity=1)

    for i in range(n):
        arr.append(i)
        assert arr.size == i + 1
        assert arr.capacity >= arr.size

    if n > 0:
        assert arr.capacity < 2 * n or n == 1
        assert arr.copies < 2 * n

    return arr.resizes, arr.copies


for n in (0, 1, 2, 3, 4, 5, 8, 9, 100, 1_000):
    print(n, verify_geometric_growth(n))
~~~

Under the **start at capacity 1, double when full** strategy, once n ≥ 2 elements exist, capacity is the smallest power of 2 not less than n, and always **strictly less than 2n**. Distinguish this condition from dynamic arrays supporting `reserve` larger than n: after over-reserving, capacity can legitimately exceed 2n.

### 15.3. Benchmarking a Real API Is Not Benchmarking the Model

Example timing Python `list.append`:

~~~python
from statistics import median
from time import perf_counter


def median_append_time(n: int, repeats: int = 5) -> float:
    if n < 0 or repeats < 1:
        raise ValueError("n must be non-negative, repeats positive")

    samples = []
    for _ in range(repeats):
        data = []
        start = perf_counter()
        for value in range(n):
            data.append(value)
        samples.append(perf_counter() - start)

    return median(samples)


for n in (100, 1_000, 10_000, 100_000):
    print(n, median_append_time(n))
~~~

This is **experimental code**, not pre-run benchmark data. It includes the cost of `range(n)`, integer creation, method lookup, and Python memory management; it does not isolate **`list` buffer reallocations**.

When benchmarking:

- Run multiple trials and report median or distribution, not a single run time.
- Separate **data generation time** from array operations when measuring pure container cost.
- Measure both non-expanding and expanding cases if analyzing latency spikes.
- Record language version, runtime, CPU, RAM, element size, and system load.
- Measure **peak memory** rather than looking only at `capacity`, especially with objects and GC.
- Test a workload with **middle insertions/deletions** rather than declaring a dynamic array suitable from end-append measurements alone.

### 15.4. Complexity Analysis and Benchmarks Answer Different Questions

Proving \(O(1)\) amortized append under doubling is a conclusion **about total modeled operation counts**; it holds as n grows arbitrarily large within the model.

A benchmark stating "adding 100,000 elements took X ms" is an **observation on a specific machine, runtime, and dataset**. It helps predict behavior under similar conditions, but neither proves \(O(1)\) nor guarantees individual resize deadlines.

Good engineering uses **both**: theoretical analysis to select scalable architectures, and measurements to catch large constants, memory pressure, cache misses, or OS limits.

## 16. Common Misconceptions

| Misconception | Why wrong or incomplete? | Correct understanding |
| --- | --- | --- |
| "`size` and `capacity` are always equal." | Dynamic arrays deliberately keep spare slots to avoid constant reallocation. | \(\texttt{size}\le\texttt{capacity}\), and often smaller. |
| "`capacity=100` means element 99 can be read." | Spare region does not contain existing logical elements. | Valid indices depend on **size**. |
| "A dynamic array is a linked list." | Dynamic arrays use contiguous modeled slots; linked lists use nodes and pointers. | Indexed access and locality characteristics differ. |
| "Every append has \(O(1)\) worst-case." | Expansions can move all n existing elements. | Append is **\(O(1)\) amortized** under geometric growth, but individual calls can be \(O(n)\). |
| "Amortized means averaging over random inputs." | Bounds total cost over an operation sequence without probability distributions. | Distinguish amortized from average/expected. |
| "To save RAM, grow by only 1 slot each time." | Allocation and copy costs can become quadratic. | Geometric growth trades spare RAM for linear total time. |
| "Adding more spare RAM is always faster." | Huge allocations waste RAM, risk paging, and pressure caches. | Choose policy based on data size and workload. |
| "Popping the end must immediately free all unused slots." | Shrinking too often can cause allocation thrashing. | Keep capacity or shrink using well-separated thresholds. |
| "When size drops to half capacity, shrink by half immediately." | Alternating append/pop at the boundary causes repeated grow/shrink cycles. | Use hysteresis, e.g., shrink at one-quarter. |
| "Reserving 100 more slots means 100 more elements exist." | Reserve prepares space without necessarily changing size. | `reserve` differs from `resize`. |
| "Reserve always makes code faster." | Over-estimating or repeated reserves can waste RAM and work. | Reserve wisely when scale is known and benefit is evidenced. |
| "An expansion only needs memory for the new buffer." | Old and new buffers may need to coexist during transfer. | Consider **peak RAM**, not just final capacity. |
| "After expansion, old pointers to elements stay safe." | `std::vector` can reallocate, invalidating pointers/references/iterators. | Re-acquire references per container contract. |
| "Python list stores integers contiguously like a C array." | Common Python lists store references to objects. | Distinguish reference slots from actual object payloads. |
| "Java/C++/Python all double capacity." | Specific growth rules differ and are not always API contracts. | Treat doubling only as a **specified model**. |
| "Since `append` is fast, `insert(0,x)` is fast too." | Front insertion shifts n elements even with free slots. | Choose deque or ring buffer if both-end operations are needed. |
| "`O(n)` always means n bytes." | Big-O only describes growth order; overhead and element types affect actual bytes. | Define slot, type, metadata, and measure RAM. |
| "Virtual memory lets arrays grow forever." | Address space, RAM, quotas, and allocators are finite. | Handle resource errors and bound inputs. |
| "Dynamic arrays can be shared across threads without sync." | Concurrent writes or growth during reads cause data races. | Design synchronization and container ownership. |
| "`clear` means sensitive data is wiped from memory." | Lowering size/freeing objects does not guarantee overwriting sensitive bytes. | Use properly designed wiping and secret management mechanisms. |

### 16.1. Concepts Easily Confused in Interviews or Code Reviews

**`O(1)` worst-case** means a constant bound on the cost of **every individual operation** within the model. **`O(1)` amortized** means that for a given sequence of m operations, **total cost is bounded by \(O(m)\)**; individual operations may still be expensive.

**Capacity** is how many slots can be held before expanding, **not total RAM**. **Reserve** alters or guarantees minimum capacity, **not size**. **Resize** changes logical element count, potentially constructing/destroying values.

**Logical element deletion** differs from **returning memory to the allocator**, which differs from **returning physical RAM to the OS**. An element removed from an array is not guaranteed to have its byte traces securely erased.

### 16.2. Checklist Before Writing an Append Loop

Before using a dynamic array to store incoming data:

1. Is there a known **upper bound** on element count?
2. What are the average length and element size?
3. Will there be frequent **front or middle** insertions/deletions?
4. Do pointers/references/iterators need to remain valid across appends?
5. How many such structures coexist; is total **spare RAM** significant?
6. Could **adversarial input** bloat capacity?
7. If RAM is exceeded or allocation fails, what is the system policy?
8. Are there **per-operation latency bounds**?
9. Do other threads access or mutate the contents concurrently?
10. Would a deque, ring buffer, chunked array, or stream fit better?

If several items remain unclear, concluding "use a dynamic array because append is fast" still lacks design justification.

## 17. Guided Practice Exercises

### Exercise 1 — Trace Size, Capacity, and Moves

**Problem:** An empty array starts at capacity 1 and doubles whenever full. Append values 1 through 9. After each append, record `size`, `capacity`, and old elements moved in that step.

**Suggested answer:**

| Size after | Capacity | Old slots moved in that step |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 1 |
| 3 | 4 | 2 |
| 4 | 4 | 0 |
| 5 | 8 | 4 |
| 6 | 8 | 0 |
| 7 | 8 | 0 |
| 8 | 8 | 0 |
| 9 | 16 | 8 |

Total moves are **15**, total new-element writes are **9**, total modeled work is **24**, averaging about **2.67 operations/append** counting only those two operation types. One append had to move 8 old elements, yet the whole sequence remains linear in n.

### Exercise 2 — Prove the Total Copy Formula

**Problem:** Under doubling starting from capacity 1, prove that total element moves across n appends is less than 2n.

**Hint:** Each expansion moves a power-of-2 number of old slots. The sum of all powers of 2 less than n has the form:

\[
1+2+\cdots+2^k=2^{k+1}-1.
\]

Since \(2^k<n\), this sum is less than 2n. Adding n new-element writes gives total cost under 3n. Note n = 0 and n = 1 as cases needing zero moves.

### Exercise 3 — Compare Growing by Exactly One Slot

**Problem:** For 1,000 appends, how many old elements must be moved in the model by an array starting at capacity 0 that always grows by 1 slot? Compare with doubling.

**Answer:** Growing by 1 slot moves:

\[
\frac{1000\cdot999}{2}=499\,500\text{ slots}.
\]

Starting at capacity 1 and doubling moves 1, 2, 4, ..., 512, totaling:

\[
1+2+\cdots+512=1023\text{ slots}.
\]

The doubling model uses spare slots and far fewer allocations, in exchange for potentially holding capacity 1024 right after the 1000th element. **Do not add a fixed allocation cost** without defining the cost model; the comparison above counts only old-slot moves.

### Exercise 4 — Growth Factors 1.5x vs. 2x

**Problem:** Start at capacity 1. Define growth when full as \(\max(C+1,\lceil1.5C\rceil)\), or choose doubling. Trace up to 10 elements. Record final capacity and number of expansions.

**Hint:** With 1.5x (per the stated rule), capacities can follow:

~~~text
1 → 2 → 3 → 5 → 8 → 12
~~~

After 10 appends: **capacity 12**, **5 expansions**. With doubling:

~~~text
1 → 2 → 4 → 8 → 16
~~~

After 10 appends: **capacity 16**, **4 expansions**. Doubling leaves more empty slots but performs fewer allocations in this example. Both retain \(O(1)\) amortized append cost for any fixed factor greater than 1.

### Exercise 5 — Counterexample for Premature Shrinking

**Problem:** Policy: double when full, halve immediately when size ≤ capacity/2. Find an append/pop sequence causing continuous reallocations.

**Hint:** Start with `size=2, capacity=2`. Perform:

~~~text
append → size=3, capacity=4 (grow)
pop    → size=2, capacity=2 (shrink)
append → size=3, capacity=4 (grow)
pop    → size=2, capacity=2 (shrink)
~~~

Explain why this is **thrashing**, and why shrinking at the **one-quarter** threshold separates the two resize triggers.

### Exercise 6 — Add an Insert Method to the Simulator

**Problem:** Add `insert(index, value)` to `DynamicArray` from Section 9. Allow \(\;0\le index\le size\). Expand first if full, then shift elements from index to size−1 **right by one slot**, in **right-to-left order**.

**Suggested implementation:**

~~~python
def insert_into_dynamic_array(arr: DynamicArray, index: int, value):
    if not (0 <= index <= arr.size):
        raise IndexError("Invalid insertion position")

    if arr.size == arr.capacity:
        arr._grow_to(2 * arr.capacity)

    # Lesson model permits accessing internal attributes.
    for j in range(arr._size, index, -1):
        arr._slots[j] = arr._slots[j - 1]

    arr._slots[index] = value
    arr._size += 1


arr = DynamicArray()
for x in (1, 2, 3):
    arr.append(x)

insert_into_dynamic_array(arr, 1, 99)
assert arr.to_list() == [1, 99, 2, 3]
~~~

Why shift **right-to-left**? Starting from the left overwrites the next element before reading it, losing data. Inserting at `index` shifts **`size - index`** elements, excluding full-array transfer if expansion occurs; hence worst-case \(O(n)\).

**Note:** This illustrative function intentionally accesses internal attribute `_slots` for visibility; production APIs should encapsulate insertion inside the class itself and handle full typing/exception rules.

### Exercise 7 — Distinguish Reserve from Resize

**Problem:** Does the following C++ snippet have a bug?

~~~cpp
std::vector<int> v;
v.reserve(100);
v[50] = 7;  // Wrong: size is still 0.
~~~

**Answer:** Yes. `reserve(100)` only ensures minimum capacity; it does not create 100 `int` elements. Assigning `v[50]` while `size()==0` is out of valid element bounds and can lead to undefined behavior. To create 100 elements, use `v.resize(100)` before assigning, or use `push_back` to append elements in order.

### Exercise 8 — Choosing a Structure for FIFO

**Problem:** A system performs hundreds of thousands of `enqueue` and front `dequeue` operations. A student uses Python `list.append(x)` and `list.pop(0)`. What problem will arise?

**Hint:** End append is usually fast; `pop(0)` must shift remaining elements, so when the queue is long it can take \(O(n)\) per call. Using `collections.deque` or a circular buffer reduces both-end operation costs. Also check capacity bounds and full policies if ingesting continuous data.

### Exercise 9 — Risk of Holding a Pointer into a Vector

**Problem:** A C++ snippet stores `int* p = &v[0]` when v is non-empty, then calls `v.reserve(k)` with k > old capacity. Afterward the code reads `*p`. What is the issue?

**Answer:** Reserving beyond capacity requires reallocation; pointer `p` into the old region is **invalidated**. `p` must not be dereferenced again. Re-acquire the pointer/reference from the vector after the operation or redesign data ownership.

### Exercise 10 — Is Over-Reserving Always Good?

**Problem:** A service holds 10,000 small lists, each normally containing 5–10 elements, yet calls `reserve(1_000)` out of "safety." Analyze the risk.

**Hint:** If each slot holds an 8-byte reference in a simple model, 10,000 lists × 1,000 slots can require around **80,000,000 bytes ≈ 76.3 MiB just for storage slots**, before metadata and objects. In practice only ~100,000 slots are used in the example. Excessive reserving leaves large regions idle; forecast based on size distributions, set limits, measure peak RAM, or let containers grow automatically when counts are uncertain.

### Exercise 11 — Choosing Between Dynamic Array and Streaming

**Problem:** A program only needs to **count valid lines** in a 50 GiB file. Should it read the entire file into a dynamic array before counting?

**Hint:** No. One can keep a `count` variable, read line by line, validate, and increment; auxiliary memory **does not grow with line count** if each line is processed independently with bounded length/buffering. Storing all data in a dynamic array could exhaust RAM for no benefit. However, if the problem needs random re-access to every line, an index or another storage mechanism may be needed.

### Exercise 12 — Do Amortized and Worst-Case Contradict?

**Problem:** A vector has 1,000,000 elements and capacity 1,000,000. One append could move all one million elements—does that mean "append is \(O(1)\) amortized" is false?

**Answer:** No. The amortized statement does not guarantee **every call** is fast. It states that total cost of an append sequence under geometric growth is linearly bounded in total elements added. If strict per-call deadlines exist, pre-reserve sufficiently, choose a bounded structure, or avoid allocations during sensitive phases.

## 18. Summary and Selection Rules

### 18.1. Key Formulas and Rules to Remember

| Quantity / Rule | Result in the stated model |
| --- | --- |
| Size invariant | \(0\le size\le capacity\) |
| Spare capacity | \(capacity-size\) slots |
| Indexed access | \(O(1)\) |
| Append when slot free | \(O(1)\) |
| Append triggering n-element expansion | \(\Theta(n)\) for that call |
| n appends, doubling when full | Total \(\Theta(n)\), hence **\(O(1)\) amortized per append** |
| Total old-slot moves when doubling from cap 1 | Strictly less than \(2n\) after n appends |
| n appends, growing by 1 slot | Total \(\Theta(n^2)\) from moves |
| Insert/delete at front of array | \(O(n)\) from shifting suffix |
| Pop back without shrinking | \(O(1)\) in unit model |
| Shrink by half at 1/4 full | Can preserve \(O(1)\) amortized for append/pop sequences under standard assumptions |
| Pre-reserve sufficient capacity | Can avoid reallocations during appends up to reserved threshold |
| Slot memory for n elements, geometric growth | \(O(n)\) growth order |

**Note:** These bounds assume constant cost to read/write/move a slot; if T contains large objects or content-dependent move/copy costs, element cost must be added to the model.

### 18.2. Five Questions Before Optimizing

**One — Which operation dominates?** If mainly end-appends and indexed reads, dynamic arrays fit well. If mainly front-pops, deque/ring buffer may be better.

**Two — Is the final size known?** If yes, reasonable reserving reduces allocations; if no, geometric growth keeps total data movement well-bounded.

**Three — Is RAM sufficient and is reallocation peak acceptable?** Doubling performs fewer expansions but keeps more spare slots, and during buffer transfer both old and new regions may coexist.

**Four — Are references retained across expansions?** For C++ vectors, check pointer/iterator/reference invalidation; for all languages, insertions/deletions can shift index positions.

**Five — Are there deadlines, concurrency, or untrusted inputs?** If so, control allocation, synchronization, input size limits, and out-of-capacity policies.

### 18.3. Conclusion

A **dynamic array** combines the **efficient indexed access** of a contiguous array with the ability to **change logical length**. To avoid reallocating after every insertion, it reserves capacity larger than size; through **geometric capacity growth**, a sequence of appends has **linear total cost**, even though a single append triggering expansion may move all existing elements.

This result must be understood accurately: **\(O(1)\) amortized is not \(O(1)\) worst-case for an individual call**; **`reserve` is not `resize`**; **deleting elements does not immediately return RAM**; and **reallocation can invalidate references to the old region**. Growth factor, shrink strategy, data type layout, load levels, and memory limits all alter real-world performance.

When choosing a data structure, start from the **operation specification**, analyze **complexity and invariants**, then verify through **simulation, timing, and peak RAM measurements**. That mindset links dynamic arrays to foundational computer science topics—**information representation, algorithm design, amortized analysis, program correctness**—as well as how programs actually allocate, access, and protect data across **operating systems, networks, and databases**.
