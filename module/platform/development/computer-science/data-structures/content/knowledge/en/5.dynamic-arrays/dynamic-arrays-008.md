# Shrinking Capacity and Avoiding Repeated Grow–Shrink Thrashing

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure fundamentals across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time and memory complexity to select the right structure for each problem.  
> **Chapter:** Dynamic Arrays

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **existing elements (size/length)** from **allocated capacity (capacity)** and explain why a dynamic array may retain empty memory after deleting elements.
2. Explain when storage should be **shrunk**, and why shrinking too early leads to **resize thrashing**.
3. Design the rule **double when full; halve when element count drops to at most one quarter of capacity**, while maintaining key invariants.
4. Distinguish the **O(n) cost of a single reallocation** from the **O(1) amortized cost** of a sequence of end append/pop operations.
5. Weigh memory, latency, locality, workload predictability, and library policies before deciding whether to auto-shrink or retain capacity.

## 1. Problem: data was deleted, why is memory still large?

Suppose a logging application temporarily holds up to one million elements. After the peak subsides, most elements are deleted, leaving only 10,000 records.

~~~text
At peak:
size = 1,048,576, capacity = 1,048,576
[x][x][x][x][x][x][x][x] ... [x]

After deleting most items, if NOT shrunk:
size = 10,000, capacity = 1,048,576
[x][x] ... [x][ ][ ][ ][ ] ... [ ]
           |<----- many reserved slots ----->|
~~~

Empty slots let the array add new elements without reallocating yet. However, if data volume will stay low for a long time, keeping a huge reserved region may be unreasonable.

The question arises: **When should an array shrink to save memory without reallocating and recopying too often?**

## 2. Size and capacity: two different quantities

For a typical dynamic array:

- **size (n):** Number of logical elements currently stored. Valid element indices are **0 ≤ i < n**.
- **capacity (C):** Number of slots the allocated storage can hold before needing to grow. Normally **0 ≤ n ≤ C**.
- **Slack/unused capacity:** Number of slots without elements, equal to **C − n**.
- **Utilization factor (load/occupancy):** If C > 0, let **α = n / C**.

Example:

| n | C | Unused slots C − n | Utilization α |
| ---: | ---: | ---: | ---: |
| 8 | 8 | 0 | 100% |
| 9 | 16 | 7 | 56.25% |
| 4 | 16 | 12 | 25% |
| 4 | 8 | 4 | 50% |
| 0 | 4 | 4 | 0% |

For a self-resizing array, **capacity can exceed size** to reduce allocation count. Depending on implementation, elements may be stored directly in slots or slots may hold **references/pointers** to other objects. Thus, memory computed from capacity is not necessarily the entire memory of the objects.

### Invariants to maintain

A simple implementation can pick a **minimum capacity C_min = 4** and commit to:

~~~text
C >= C_min > 0
0 <= n <= C
Valid elements sit at indices 0, 1, ..., n-1.
Element order is preserved upon reallocation.
Slots from n to C-1 do not belong to the logical element sequence.
~~~

These are internal invariants. After every successful **append** or **pop**, the structure must continue satisfying all conditions above.

## 3. Why must a dynamic array reallocate?

Suppose the array is full: **n = C = 8**. To add the ninth element, the structure needs a sufficiently large storage region.

A common capacity-growth policy:

1. Allocate a new buffer with **capacity = 2C = 16**.
2. Copy or move the **n = 8** existing elements to the new buffer.
3. Add the ninth element at index 8.
4. Switch to the new buffer and free the old buffer per the corresponding memory management model.

~~~text
Before append: n=8, C=8
[0][1][2][3][4][5][6][7]

After append(8): n=9, C=16
[0][1][2][3][4][5][6][7][8][ ][ ][ ][ ][ ][ ][ ]
~~~

An expansion can take **O(n)** time because n elements must be moved; non-expanding appends only write to one slot, usually **O(1)**. Considering a sequence of many appends with a fixed growth factor greater than 1, total elements ever moved are bounded by a geometric series, leading to **O(1) amortized per append**.

If each full state only grows capacity by **1 slot**, a sequence of n appends may copy about **1 + 2 + ... + (n − 1) = O(n²)** elements. This is why geometric ratio growth policies are generally more efficient.

## 4. Removing the last element does not require shrinking

With **pop()** at the end, the last element is removed from the logical sequence: **new n = old n − 1**. There are two ways to manage capacity.

**Approach A — Keep capacity unchanged:** Only decrement size, freeing or clearing the reference to the removed element. Advantage: no full data transfer occurs; subsequent appends can reuse empty slots.

**Approach B — Shrink capacity when needed:** After decrementing size, if the spare region is too large, allocate a smaller buffer and move remaining elements. Advantage: reduces retained slots; disadvantage: costs extra time, memory bandwidth, and can cause high latency on a specific pop.

There is no rule saying "every pop shrinks capacity". **Decreasing size** is a logical change; **decreasing capacity** is a storage management decision.

### Why not shrink to match size exactly?

Suppose an auto-shrink policy enforces **C = n** after every deletion:

~~~text
Initially: n=100, C=100
pop():     n= 99, C= 99  -> may have to reallocate and copy 99 elements
pop():     n= 98, C= 98  -> copy 98 elements again
...
~~~

If each step truly reallocates, a sequence of deletions can cost **O(n²)** total copy work. When the application adds an element again, the array immediately fills up. Therefore, if auto-shrinking is desired, **spare room must be left** and **shrinking must not happen on every pop**.

## 5. Repeated grow–shrink oscillation around a threshold

Suppose there is a policy:

- **Double** when the array is full and needs an append.
- **Halve** as soon as size drops to at most **half of capacity**, i.e., **n ≤ C/2**.

Imagine the array has **n = C = 8**:

~~~text
Initially:           n=8, C=8
append(x) when full: n=9, C=16 -> allocate, copy 8 elements
pop():               n=8, C= 8 -> since n<=16/2, reallocate, copy 8 elements
append(x):           n=9, C=16 -> reallocate and copy again
pop():               n=8, C= 8 -> reallocate and copy again
...
~~~

Two alternating **append, pop** operations keep element count around 8–9, yet each operation copies roughly 8 elements. At scale N, a sequence of Θ(N) oscillating operations like this can take **Θ(N²)** total time in the corresponding unfavorable configuration.

This phenomenon is called **resize thrashing**: the system continuously allocates, copies, and frees buffers because the two thresholds sit too close together.

**Cause:** After expanding from 8 to 16, utilization is right around **9/16 ≈ 56%**. Just one pop drops utilization to **8/16 = 50%**, hitting the shrink threshold immediately. Shrinking back to 8 leaves the array full again, so the next append forces expansion.

What needs fixing is **the threshold policy**, not the pop operation itself.

## 6. Separating two thresholds via hysteresis

**Hysteresis** means choosing grow and shrink conditions far enough apart that the system does not continuously flip states from small fluctuations at a single boundary.

Reference policy:

1. **Append:** If **n = C** before adding, grow capacity to **2C**, then add.
2. **Pop:** Remove the last element, decrement size. If **C > C_min** and **n ≤ C/4**, shrink capacity to **max(C_min, C/2)**.
3. After each change, preserve **0 ≤ n ≤ C** and do not lose data order.

~~~text
                   DYNAMIC ARRAY

append when full               pop until very sparse
n == C                         n <= C/4
   |                               |
   v                               v
capacity *= 2                 capacity /= 2
   |                               |
   +-------------+-----------------+
                 |
                 v
            Keep 0 <= n <= C
~~~

The **1/4 threshold** is noticeably lower than the roughly **1/2** utilization right after shrinking. Therefore, a few pops/appends right around a shrink/grow event are not enough to flip capacity back the other way.

### Why doesn't the array immediately have to shrink again after shrinking?

Suppose **C = 16**, and after pop **n = 4**. The condition **n ≤ C/4** holds, so **C shrinks from 16 to 8**. At this point:

~~~text
n = 4, C = 8, alpha = 4/8 = 1/2
~~~

To shrink further from 8 to 4, **n must drop to 2 or less**. To grow from 8 to 16, elements must be added up to 8 followed by another append. We have created a **safety margin** between capacity changes.

### Tracing operation by operation

Assume minimum capacity is 4:

| Operation | size after operation | capacity after operation | Explanation |
| --- | ---: | ---: | --- |
| Start with 8 elements | 8 | 8 | Currently full |
| **append(x)** | 9 | 16 | Full before append, so grow 8 → 16 |
| **pop()** | 8 | 16 | 8 > 16/4, no shrink |
| **pop()** | 7 | 16 | No shrink |
| **pop()** | 6 | 16 | No shrink |
| **pop()** | 5 | 16 | No shrink |
| **pop()** | 4 | 8 | 4 ≤ 16/4, shrink 16 → 8 |
| **append(y)** | 5 | 8 | Room available, no growth |
| **pop()** | 4 | 8 | 4 > 8/4, no shrink |
| **pop()** | 3 | 8 | No shrink |
| **pop()** | 2 | 4 | 2 ≤ 8/4, shrink 8 → 4 |

An **append, pop** right after shrinking **does not** cause repeated shrinking/growing. Still, allocations can occur when data genuinely rises or falls enough.

## 7. Python implementation example: simulating capacity management

Python **list** manages capacity according to its own implementation details; the class below **deliberately simulates** a dynamic array using a list as a buffer. It lets us clearly observe size, capacity, and copy timing.

~~~python
class DynamicArrayModel:
    MIN_CAPACITY = 4

    def __init__(self):
        self._size = 0
        self._buffer = [None] * self.MIN_CAPACITY
        self.resize_count = 0
        self.moved_items = 0  # Logical elements copied during resize

    @property
    def size(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buffer)

    def _resize(self, new_capacity):
        if new_capacity < max(self._size, self.MIN_CAPACITY):
            raise ValueError("new capacity is too small")

        new_buffer = [None] * new_capacity
        for i in range(self._size):
            new_buffer[i] = self._buffer[i]

        self.moved_items += self._size
        self.resize_count += 1
        self._buffer = new_buffer

    def append(self, value):
        if self._size == self.capacity:
            self._resize(2 * self.capacity)

        self._buffer[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty dynamic array")

        value = self._buffer[self._size - 1]
        self._size -= 1
        self._buffer[self._size] = None  # Clear reference to popped element

        if (self.capacity > self.MIN_CAPACITY
                and self._size <= self.capacity // 4):
            self._resize(max(self.MIN_CAPACITY, self.capacity // 2))

        return value

    def to_list(self):
        return self._buffer[:self._size]


arr = DynamicArrayModel()
for x in range(8):
    arr.append(x)

assert (arr.size, arr.capacity) == (8, 8)
arr.append(8)
assert (arr.size, arr.capacity) == (9, 16)

assert arr.pop() == 8
assert (arr.size, arr.capacity) == (8, 16)  # Does not shrink immediately

for _ in range(4):
    arr.pop()
assert (arr.size, arr.capacity) == (4, 8)    # Shrinks at 1/4
assert arr.to_list() == [0, 1, 2, 3]

arr.append(99)
assert (arr.size, arr.capacity) == (5, 8)    # Does not grow immediately
assert arr.pop() == 99
assert (arr.size, arr.capacity) == (4, 8)    # Does not shrink immediately
~~~

### Explaining decisions in the model

- **_buffer** holds capacity slots, while **_size** determines the number of valid logical elements.
- Only when **_size == capacity** must the buffer grow before appending.
- After pop, **clear the reference** in the discarded slot so the buffer does not hold an object no longer belonging to the structure (if referenced elsewhere, the object remains alive).
- When shrinking, **copy only the _size live elements**; do not copy spare slots.
- Shrinking **must not reduce capacity below _size**, and has floor **MIN_CAPACITY** to avoid operating on a 0-slot buffer.

The **to_list()** method is only for inspecting contents; list slicing here creates a new list at **O(n)** cost. It is not part of append/pop cost.

This is an **educational model**, not intended to beat Python's standard list performance: each _resize uses a new list and copies **references** to objects without deep-copying objects. In languages storing elements by value, object copy/move costs may differ.

## 8. Complexity analysis: single-operation and amortized costs

Let **n** be size before or after the operation and **C** be current capacity.

| Operation | Typical cost | Case with resize | Memory |
| --- | --- | --- | --- |
| Access valid a[i] | **O(1)** | No capacity change needed | **O(1)** auxiliary |
| append when room remains | **O(1)** | No | **O(1)** auxiliary |
| append when full | Can be **O(n)** | Grow capacity, move n elements | New buffer O(n) |
| pop not triggering shrink | **O(1)** | No | **O(1)** auxiliary |
| pop triggering shrink | Can be **O(n)** | Create smaller region, move remaining elements | New buffer O(n) |
| Append/pop sequence with doubling and 1/4 shrink | **O(1) amortized per operation** | Individual operations remain O(n) | Storage space O(n + C_min) in this model |

### Why is it called O(1) amortized?

**Amortized analysis** evaluates **the total cost of an entire sequence of operations**, including expensive ones, and distributes that cost over the sequence. It **does not** mean any single operation is always O(1), nor does it assume input operations are random.

With the policy above, we can reason:

1. **After growing** capacity from C to 2C because the array was full, roughly half of the slots are empty. To grow again, Θ(C) more elements must be added. To shrink back to C, enough must be deleted to bring size down to at most **(2C)/4 = C/2**, which also takes Θ(C) pops from the moment right after growth.
2. **After shrinking** capacity from C down to C/2 at size around C/4, new utilization is around **1/2**. To grow back, Θ(C) appends are needed to fill C/2 slots; to shrink further, Θ(C) more pops are needed to reach one quarter of the new capacity.
3. One resize only moves **O(C)** elements. Since enough normal **O(1)** operations occur between corresponding capacity changes, copy costs can be "paid for" by those operations.

Hence, under standard assumptions of constant per-element allocation and move cost, **a sequence of m append/pop operations from empty takes O(m) total cost**; the amortized cost is **O(1)** per operation.

This conclusion holds for **a policy with separated thresholds**, not every resize policy. If shrinking immediately at **n ≤ C/2**, the alternating append/pop sequence in Section 5 has no such guarantee.

### How can this be explained with "credits"?

Imagine each cheap append/pop contributes a few units of work into a **copying reserve**. After a capacity change, the algorithm must traverse a sufficiently large span of element counts before the next capacity change; operations across that span accumulate enough credits to pay for the expensive copy.

This is the intuition of the **accounting method** in amortized analysis. A formal proof can also use the **potential method**, yet the goal of this lesson is seeing the cause clearly: **separation between thresholds** avoids moving the whole array after changing a single element.

## 9. Memory trade-off: how much capacity to keep?

With the policy of halving when **n ≤ C/4**, after stabilizing following each operation, if **C > C_min** then utilization is typically above **1/4** and at most 1. In other words, when n is positive and capacity has not hit the floor, **C < 4n**; at minimum capacity, memory is dominated by C_min.

Thus, the allocated slot capacity of the model is:

~~~text
capacity = O(n + C_min)
slack = capacity - n
~~~

**Note:** This is a bound in slots, excluding sizes of referenced objects, allocator metadata, and temporary memory during resize. Upon reallocation, **old and new buffers may coexist temporarily**, raising instantaneous memory usage above steady state.

### Example with data shrinking from peak to low

Suppose there were previously **1,048,576 slots**, and after deletions only **10,000 elements** remain. With the policy of halving when size ≤ one quarter of capacity, final capacity can be **32,768 slots**:

~~~text
1,048,576 -> 524,288 -> 262,144 -> ... -> 65,536 -> 32,768

n = 10,000
C = 32,768
alpha ≈ 30.5%
~~~

If each slot holds only an **8-byte reference** (example assumption):

| Policy | Capacity | Illustrative slot memory |
| --- | ---: | ---: |
| Keep reserved region after peak load | 1,048,576 | **8 MiB** |
| Auto-shrink at 1/4 threshold | 32,768 | **256 KiB** |

The numbers are only **slot memory**; not total program RAM, excluding object memory itself, allocator overhead, or other data. **32,768** is also not the smallest capacity that can hold 10,000 elements; it is the result consistent with **a 1/4 threshold and shrink factor 2**.

### Why not set an even smaller threshold?

One could use a **1/8** threshold or keep higher capacity to avoid allocations in workloads that frequently surge again. In exchange, the spare memory multiplier can be larger.

The **1/4** threshold is an easily analyzed policy, not an optimal constant for every application. Choosing a lower threshold favors **stability and reuse of reserved space**; choosing a higher threshold favors **reclaiming RAM earlier**, though thrashing against the growth threshold must be checked.

## 10. When should you NOT auto-shrink?

### 10.1. Periodic workloads

A job queue or buffer may peak every hour, then drop near 0. If the application knows the next surge will arrive soon and RAM is not under pressure, keeping capacity can avoid many allocations.

### 10.2. Strict latency requirements

A logically simple pop might suddenly copy hundreds of thousands of elements if it triggers shrinking. If the execution path has strict latency limits, shrinking right during pop may be unsuitable. Some systems choose to **shrink only when idle**, process in batches, use another storage structure, or disable auto-shrinking.

### 10.3. Expensive element moves or reference constraints

In structures storing objects directly, resizing can involve **copy/move constructors**; large objects or objects that cannot be freely moved increase cost. With **std::vector**, when reallocation occurs, pointers, references, and iterators to prior elements can be invalidated. Library rules and caller design must be followed.

### 10.4. Memory managed by runtime

Returning a buffer to the allocator **does not guarantee the operating system immediately shows a corresponding drop in process RAM**. The allocator or runtime may keep memory for reuse. Distinguish **structure capacity**, **memory held by the allocator**, and **process RAM metrics**.

### 10.5. Only deleting elements without needing to reduce RSS

If the goal is solely dropping references to deleted objects, decrementing size and clearing logical slots may suffice. Many referenced objects can be freed while keeping the reserved slot array. The right policy depends on element cost, the allocator, and real memory pressure.

## 11. Library policies: do not guess from operation names

Popular APIs do not all commit to the "shrink at 1/4" policy.

| Tool | Size/capacity | Points to remember when shrinking |
| --- | --- | --- |
| **Python list** | **len(list)** gives element count; capacity is an implementation detail | Lists may overallocate, reclaim, or reuse per runtime strategy; Python provides no standard **list.shrink_to_fit()** API |
| **C++ std::vector** | **size()**, **capacity()**, **reserve()** | **pop_back()** reduces size; **shrink_to_fit()** is a **non-binding** shrink request per the standard; do not assume it always shrinks to size |
| **Java ArrayList** | **size()** is in API; internal array is implementation detail | **trimToSize()** requests shrinking storage near element count, yet future re-expansion must be weighed |
| **Model in lesson** | Size and capacity managed explicitly | Shrinks from C to C/2 when n ≤ C/4, with minimum floor |

**Library implementation details can change across versions and environments.** To design software with concrete constraints, read the API contract and measure with suitable tools. Do not use assumptions about Python list internal capacity to prove algorithm correctness.

### Example with std::vector

~~~cpp
#include <cstddef>
#include <vector>

void example() {
    std::vector<int> values;
    values.reserve(1000);

    for (int i = 0; i < 100; ++i) {
        values.push_back(i);
    }

    // values.size() == 100; capacity() >= 1000.
    values.pop_back();           // size becomes 99.

    values.shrink_to_fit();      // Shrink request; no guarantee capacity==size.

    // Do not use old pointers/iterators after an actual reallocation.
    std::size_t current_size = values.size();
    std::size_t current_capacity = values.capacity();
    (void)current_size;
    (void)current_capacity;
}
~~~

If knowing the application will soon add many elements, **reserve()** can avoid multiple capacity increases; if certain the reserved space is no longer needed long-term, shrinking can be considered when the cost is acceptable.

## 12. How to choose thresholds for a specific system

Before setting growth/shrink factors and thresholds, answer:

1. **What is the dominant operation path?** Only end append/pop, or frequent middle insert/delete? Middle insert/delete on a dynamic array is still **O(n)** due to shifting elements, even without resizing.
2. **Does data rise and fall in batches or oscillate element-by-element?** For workloads oscillating near a boundary, separation between shrink and grow conditions is needed.
3. **Is there a hard memory limit?** Keeping spare space speeds up appends yet uses RAM; shrinking too aggressively can raise latency.
4. **How long does copying one element take?** Copying pointers is cheaper than moving complex objects; both are affected by locality and the allocator.
5. **Can shrinking run off the main processing path?** It can be deferred to low-load periods if the application allows.
6. **Do external references/iterators stay valid after resize?** Read the specific container contract.

### A concise design process

**Step 1 — Define invariants:** 0 ≤ n ≤ C, C ≥ C_min, elements from 0 to n − 1 preserve order.

**Step 2 — Pick geometric growth:** e.g., double capacity when full.

**Step 3 — Pick shrink threshold well below post-growth utilization:** e.g., shrink at **n ≤ C/4**, shrinking down to **C/2**.

**Step 4 — Guarantee postconditions:** After shrinking, C ≥ n still holds; no lost elements, no retained invalid references, no dropping below minimum capacity.

**Step 5 — Evaluate on two metrics:** Total sequence time and **worst single-operation latency**; steady-state slot memory and **peak memory during reallocation**.

**Step 6 — Test representative workloads:** Steady growth, steady decline, threshold oscillation, repeated peaks, empty array, and single element.

## 13. Mistakes to avoid

1. **"After pop, capacity must decrease."** No. Pop decreases size; reducing capacity is a separate policy.
2. **"Shrinking right at n ≤ C/2 definitely optimizes RAM."** Can trigger shrink/grow on every append/pop near the threshold, causing continuous copying.
3. **"Dynamic array append/pop is always O(1)."** Untrue for the worst case of individual operations that resize; the right claim is usually **O(1) amortized** under a suitable policy.
4. **"O(1) amortized means every operation is equally fast."** No. A single resize can still take O(n) and create a latency spike.
5. **"Capacity is the number of existing elements."** False. Valid indices still depend on size, not capacity.
6. **"Shrinking always drops process RAM immediately."** Not guaranteed. The allocator/runtime may retain memory for reuse.
7. **"Copying an array is always deep-copying objects."** No. For reference arrays, usually only references are moved or copied; semantics differ across languages.
8. **"The 1/4 threshold must hold for every library."** No. It is a well-analyzed design, not a universal contract of every dynamic array.
9. **"Shrinking to C=n after every pop is most economical so it's always best."** Saves slots at that instant yet can cause O(n²) cost on deletion sequences and frequent reallocations.

## 14. Self-check

**Question 1.** A dynamic array has size = 7, capacity = 16. What are the valid element indices? May index 10 be read just because the memory is reserved?

**Question 2.** If currently size = 8 and capacity = 8, appending one element under the doubling policy yields what new size and capacity?

**Question 3.** Under a shrink-at-n ≤ C/2 policy, why can the sequence **append, pop, append, pop** around size = 8 and capacity = 8 cause thrashing?

**Question 4.** Under a shrink-at-n ≤ C/4 policy, starting from size = 9 and capacity = 16, how many pops are needed to shrink to capacity = 8 for the first time?

**Question 5.** After shrinking from C = 16 to C = 8 at n = 4, how low must size drop to shrink further to C = 4?

**Question 6.** Two consecutive pops can have vastly different actual runtimes despite both removing the last element. Why?

**Question 7.** If an array has n = 10,000, C = 32,768, and each slot stores an 8-byte reference, how many KiB of slot memory are retained? Is this already total RAM of the array and objects?

**Question 8.** Why can total time of m append/pop operations under doubling and 1/4-shrink be O(m), even though a specific shrink call can be O(n)?

**Question 9.** In C++, does calling **std::vector::shrink_to_fit()** guarantee capacity equals size afterward?

**Question 10.** An application processes data that surges hourly and then drops nearly empty for a few minutes. Should it always shrink immediately upon hitting the 1/4 threshold? State two factors to consider.

<details>
<summary>Answer hints</summary>

1. Valid indices are **0..6**; **10** is invalid because capacity does not create additional logical elements.
2. After append: **size = 9**, **capacity = 16**.
3. Append grows C 8 → 16 at n = 9; pop to n = 8 hits threshold 16/2 and shrinks 16 → 8; next append must grow again. Every step can copy many elements.
4. **5 pops**: 9 → 8 → 7 → 6 → 5 → 4. Only at n = 4 does n ≤ 16/4 hold.
5. Size must drop to **2 or less** because the next threshold is 8/4 = 2.
6. One pop only decrements size in O(1); another pop can trigger reallocation and copying of live elements, taking O(n).
7. **32,768 × 8 = 262,144 bytes = 256 KiB** for slots. Excludes referenced objects, metadata, allocator overhead, and temporary memory.
8. After every capacity change under separated thresholds, enough cheap operations must occur before the next change; they amortize the O(n) copy cost.
9. **No**. It is a non-binding shrink request per the standard.
10. Consider **duration of low-load window, likelihood of imminent re-growth, RAM limit, allowed latency, and allocation/copy cost**; one may retain spare space or shrink during low load.

</details>

## Summary

**A dynamic array has size as the number of existing elements, and capacity as the number of reserved slots.** Removing elements reduces size but does not require reducing capacity. Shrinking helps reduce empty space, yet shrinking too early at the half threshold while doubling when full can cause repeated data copying near the threshold.

An easily analyzed policy is **doubling capacity when full** and **halving when size is at most one quarter of capacity**, with a suitable minimum capacity. The gap between thresholds prevents oscillation, giving **O(1) amortized** over append/pop sequences under standard assumptions; individual resizes can still be **O(n)**. When applying this, weigh memory, latency, invariants, library traits, and actual workloads to select the right data structure.
