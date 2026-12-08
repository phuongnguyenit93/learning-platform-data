# Pre-reserving Capacity When Data Scale Is Known

## 1. Problem: knowing beforehand that many elements will be added

Suppose a program needs to read **100,000 events** from a file that has metadata recording the record count. The program appends each event one by one into a **dynamic array**. If it keeps appending from an empty array, at several points the array will run out of room, having to allocate a larger storage region and transfer existing elements to the new region. When the expected scale is already known, we can **reserve capacity** upfront to reduce allocations and element moves.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, while analyzing **invariants, operations, and time and memory complexity** to choose suitable structures. This lesson in the **Dynamic Arrays** chapter focuses on a concrete implementation decision: **when to pre-allocate capacity for a dynamic array, how to do it, and the accompanying trade-offs**.

After this lesson, you will be able to:

1. Accurately distinguish **size/length** from **capacity**, and **reserve** from **resize**.
2. Explain allocation cost, element copying/moving, and the meaning of **O(1) amortized** when appending at the end.
3. Use appropriate capacity-reservation APIs in C++, Java, and Rust; recognize Python's limitations.
4. Estimate capacity to reserve, accounting for memory impact and misprediction cases.
5. Verify correctness, measure capacity-growth counts, and avoid **reserve** patterns that worsen performance.

## 2. Two different numbers: size and capacity

A dynamic array typically manages two quantities:

- **Size (length):** number of elements **currently existing**, which can be read and processed as valid elements.
- **Capacity:** maximum number of elements that can fit in the current storage region **before needing reallocation** to grow the element count. This capacity can exceed size.

For a dynamic array with **size = 3, capacity = 8**, the conceptual model is:

~~~text
Index:       0     1     2     3     4     5     6     7
            +-----+-----+-----+-----+-----+-----+-----+-----+
Container:  |  A  |  B  |  C  |     |     |     |     |     |
            +-----+-----+-----+-----+-----+-----+-----+-----+
              <--- size = 3 ---> 
              <-------------- capacity = 8 ------------->
~~~

**Fundamental invariant:** \(0 \le \text{size} \le \text{capacity}\). Only positions inside the valid element domain may be accessed as existing objects. The spare capacity **is not yet added elements**; in languages with direct memory management like C++, this region may not even contain initialized objects yet.

| Situation | Size | Capacity | Meaning |
| --- | ---: | ---: | --- |
| New array, no elements added yet | 0 | Implementation-defined | No valid elements yet |
| Reserved at least 8 slots, nothing added yet | 0 | At least 8 | Spare room exists, not 8 elements |
| Add three elements | 3 | At least 8 | Three valid elements |
| Continue adding up to exact capacity | 8 | At least 8 | May not need to grow storage yet |
| Add more when size equals capacity | 9 | New capacity larger than before | Must have more room; reallocation typically occurs |

Exact capacity numbers after expansion depend on the library and allocation policy. **Never assume calling reserve(8) makes capacity equal exactly 8**; APIs usually only guarantee capacity is **at least** 8.

## 3. Why does a dynamic array need to expand?

Most dynamic arrays store elements or element references in a contiguous region to enable **O(1) indexed access**. If the current region runs out of capacity, the library must find a sufficiently larger region, move existing elements there, and free the old region when appropriate.

An illustrative sequence under a capacity-**doubling** policy:

~~~text
Add 1st element:   size 1, capacity 1
Add 2nd element:   size 2, capacity 2   -> needs new region
Add 3rd element:   size 3, capacity 4   -> needs new region
Add 4th element:   size 4, capacity 4   -> no new region needed
Add 5th element:   size 5, capacity 8   -> needs new region
...
~~~

**This is only an illustrative model.** C++ vector, Java ArrayList, Rust Vec, and other runtimes may choose different growth factors, initial capacities, and allocation strategies. Do not write application logic relying on exact capacity sequences.

### 3.1. Cost of a single append

If size is still less than capacity, appending at the end usually creates/writes one element and increments size: **O(1)** assuming constant element construction cost. If size already equals capacity, one append may have to move or copy \(n\) elements: **O(n)** in that case.

However, under a capacity-growth policy **by a factor greater than 1**, total elements moved across a sequence of \(n\) appends is **O(n)**. For example, under doubling, total elements moved across expansions take the form:

\[
1 + 2 + 4 + 8 + \dots + 2^k < 2^{k+1} = O(n).
\]

Adding \(n\) new-element construction operations, the whole sequence is **O(n)**; amortized average per append is **O(1) amortized**.

**Important:** O(1) amortized **does not say every individual append is always O(1)**. An individual expansion can still be expensive due to allocation and data movement.

### 3.2. What does reserve change?

If we know there will be at most \(N\) elements and reserve **at least N slots** while the array is empty, we can perform up to N end appends **without needing to expand storage due to running out of capacity during the append sequence**. Elements are still constructed and added one by one; reserve does not eliminate element construction cost.

In other words, reserve primarily **eliminates or reduces container-growth work during the insertion phase**, rather than turning all array operations into O(1). Middle insertions and deletions may still have to shift O(n) elements to preserve order.

## 4. Reserving capacity: operation, conditions, and complexity

With a **reserve(N)**-style API, the goal is usually to guarantee **capacity ≥ N**, while **leaving size unchanged**.

1. **Before reserve:** size = n, capacity = c.
2. **If \(N \le c\):** usually no reallocation is needed; size stays unchanged.
3. **If \(N > c\):** the library may allocate a larger region and transfer the n existing elements; size remains n.
4. **After successful reserve:** capacity is at least N; appending at the end will not need expansion while size stays below capacity.

Therefore, **reserve on an array already holding n elements** can take **O(n)** time if elements must be moved. On an empty array, it does not need to copy existing elements, though it still pays the cost of requesting memory. The O(n) analysis here covers the work of handling existing elements; actual allocator and OS costs may vary.

| Command/concept | Changes size? | May change capacity? | Creates new elements? |
| --- | --- | --- | --- |
| **reserve(N)** | No | Yes, if not enough room | No |
| **resize(N)** | May increase/decrease to N | May grow if exceeding capacity | Yes, when increasing size |
| **append/push_back(x)** | Increases by 1 | Yes, if out of room | Yes, for element x |
| **clear()** | Resets to 0 | Usually does not reduce capacity in vector | Destroys/drops existing elements |
| **shrink_to_fit()** (if supported) | No | May request reducing spare space | Not a hard promise to reclaim all |

API names and guarantees vary across languages. This table describes the general idea; to deduce exact behavior, consult each library's contract.

## 5. C++ example: std::vector::reserve

**std::vector** is C++'s standard dynamic array. The **reserve** method requests a minimum capacity; **size** stays unchanged after reserve. Once sufficient capacity exists, **push_back** continues adding objects at the end of the valid element range.

~~~cpp
#include <cassert>
#include <cstddef>
#include <iostream>
#include <vector>

int main() {
    constexpr std::size_t expected_count = 100000;
    std::vector<int> samples;

    samples.reserve(expected_count);
    assert(samples.size() == 0);
    assert(samples.capacity() >= expected_count);

    for (std::size_t i = 0; i < expected_count; ++i) {
        samples.push_back(static_cast<int>(i));
    }

    assert(samples.size() == expected_count);
    assert(samples.front() == 0);
    assert(samples.back() == static_cast<int>(expected_count - 1));

    std::cout << "size=" << samples.size()
              << ", capacity=" << samples.capacity() << '\n';
}
~~~

**What this snippet guarantees:**

- After reserve succeeds, size is still 0; we **must not access samples[0] right then**.
- Capacity after reserve is **at least** 100,000, not necessarily equal to 100,000.
- Across the next 100,000 appends, the vector will not have to allocate a new container due to insufficient capacity.
- Each push_back still constructs an element; reserved capacity does not represent pre-existing elements.

### 5.1. Common mistake: confusing reserve with resize

~~~cpp
constexpr std::size_t count = 5;

std::vector<int> a;
a.reserve(count);
// a.size() == 0; a[0] is not a valid element yet.
for (std::size_t i = 0; i < count; ++i) {
    a.push_back(static_cast<int>(i));
}
// a.size() == 5

std::vector<int> b;
b.resize(count);
// b.size() == 5; int elements already have initialized values.
for (std::size_t i = 0; i < count; ++i) {
    b[i] = static_cast<int>(i);
}
// b.size() == 5
~~~

Both approaches above **are valid**, but serve two different patterns:

- **Reserve + push_back:** fits when creating elements **gradually**, knowing expected count yet not having values yet.
- **Resize + indexed write:** fits when needing **N existing elements right away** to fill values directly by index.

**Do not call resize(count) and then push_back count times** if only wanting count elements: then the final size becomes **2 × count**, because resize already created count elements before appending.

### 5.2. Reserving when the vector already holds elements

~~~cpp
std::vector<int> values = {10, 20, 30};
values.reserve(100);

// Three elements may have moved to a new region.
// Contents and size remain 3.
assert(values.size() == 3);
assert(values[1] == 20);
assert(values.capacity() >= 100);
~~~

If reserve actually causes the vector to reallocate, **pointers, references, and iterators pointing to old elements are invalidated**. After reserve or appending beyond capacity, reacquire iterators/references from the vector. If no reallocation occurs, reserve itself does not invalidate them; other insert/erase operations still have their own invalidation rules.

### 5.3. Reserve does not make middle insertion faster

Even when capacity suffices, to insert at position i of a vector while keeping order, elements from i onward usually must shift right. This still costs O(n) in the worst case. Similarly, middle deletion usually shifts elements left. Reserve only addresses **potential container expansion**, not the shifting requirement imposed by ordering.

## 6. Equivalent APIs in other languages

| Language/structure | How to pre-reserve | Distinction to remember |
| --- | --- | --- |
| **C++ std::vector** | **reserve(N)** | Capacity at least N; size unchanged |
| **Java ArrayList** | **new ArrayList<>(N)** or **ensureCapacity(N)** | Element count via **size()** does not grow when only reserving |
| **Rust Vec** | **Vec::with_capacity(N)** or **reserve(additional)** | **reserve(additional)** is based on **len + additional**, not simply an absolute capacity |
| **Python list** | No public **reserve** API | **[None] * N** creates N real elements, not a reserve |

### 6.1. Java: ArrayList and ensureCapacity

~~~java
import java.util.ArrayList;

public class ReserveDemo {
    public static void main(String[] args) {
        int expectedCount = 100_000;

        ArrayList<String> names = new ArrayList<>(expectedCount);
        // Alternatively:
        // ArrayList<String> names = new ArrayList<>();
        // names.ensureCapacity(expectedCount);

        System.out.println(names.size()); // 0

        for (int i = 0; i < expectedCount; i++) {
            names.add("item-" + i);
        }
        System.out.println(names.size()); // 100000
    }
}
~~~

ArrayList stores object **references**; reserving capacity mainly reserves room for references, **not pre-creating 100,000 strings**. To read an element via **get(i)** or modify via **set(i)**, the element at i must actually exist; calling ensureCapacity does not make get(0) valid while the list is still empty.

### 6.2. Rust: Vec::with_capacity and Vec::reserve

~~~rust
fn main() {
    let mut values: Vec<i32> = Vec::with_capacity(5);
    assert_eq!(values.len(), 0);
    assert!(values.capacity() >= 5);

    for value in 0..5 {
        values.push(value);
    }
    assert_eq!(values.len(), 5);

    // From here, to append at least 10 more elements without
    // running out of capacity, reserve 10 additional slots over len.
    values.reserve(10);
    assert!(values.capacity() >= values.len() + 10);
}
~~~

In Rust, **reserve(additional)** guarantees minimum capacity of **len + additional** if not already sufficient. It does not mean "set capacity equal to additional". **reserve_exact** asks to avoid deliberate geometric overallocation, yet the allocator may still allocate more; do not assume capacity equals the exact requested number.

### 6.3. Python: do not confuse a populated list with a reserved region

Python **list** manages capacity automatically on append; no direct reserve API is exposed. Creating a list via:

~~~python
n = 5
values = [None] * n  # len(values) == 5, five None elements already exist.

for i in range(n):
    values[i] = i    # Overwrite existing elements.

assert values == [0, 1, 2, 3, 4]
~~~

This is **pre-creating N valid positions**, closer to resize than reserve. If appending n times after **[None] * n**, the list will have **2n elements**, not n. When element count is known and values can be generated immediately, a list comprehension can be clearer:

~~~python
values = [i * i for i in range(5)]
assert len(values) == 5
~~~

Do not try to manipulate Python list's internal capacity directly in ways that depend on implementation details.

## 7. Performance benefit analysis

### 7.1. Comparing build sequences

Given N elements with constant construction cost per element:

| How the dynamic array is built | Container requests | Old-element moves | Total time to add N elements |
| --- | --- | --- | --- |
| **No reserve**, geometric growth | O(log N) container growths | O(N) cumulative moves | O(N), O(1) amortized per append |
| **Reserve ≥ N once when empty** | One initial space allocation (per implementation) | No element moves **from growth during N appends** | O(N), O(1) per append while space remains |
| **Reserve +1 unit per iteration** | Can be O(N) reallocations | Can be O(N²) cumulative moves | Can be O(N²) |

Reserve **does not change the overall Big-O order** compared to an efficient geometric growth policy: both are still O(N) to add N elements. It eliminates unnecessary **allocation and move overhead**, which can improve runtime and reduce latency spikes.

### 7.2. A single allocation still has cost

Reserve is not free: the system must secure a sufficiently large address/memory region, and may have to move existing elements. Therefore, pre-reserve **before bulk additions**, especially when the vector is empty, if a reasonable scale is known.

For elements expensive to copy or move, avoiding reallocations can yield greater benefits than for small-integer arrays. Yet the degree of improvement depends on element type, library, compiler, allocator, cache, and real workload; there is no fixed speedup ratio.

## 8. Memory trade-offs when forecasting element count

Suppose N elements must be stored, each slot taking b bytes. Storage reserved for slots in a contiguous value-type array is roughly:

\[
M_{\text{slots}} \approx \text{capacity} \times b.
\]

For **std::vector<int>**, **capacity × sizeof(int)** estimates the element region, excluding metadata and other memory costs. For **std::vector<std::string>**, the vector region holds string objects, while character data may use separate allocations. For **Java ArrayList**, the capacity region holds references, not entire object contents.

### 8.1. Accurate, under-, and over-forecasting

| Forecast | Consequence |
| --- | --- |
| **Close to actual scale** | Reduces reallocations, little unused capacity |
| **Significantly smaller** | May still need to expand when actual elements exceed capacity |
| **Much larger** | Holds unused reserved space, potentially raising memory pressure |
| **Extremely large or untrusted** | Allocation request may fail; do not allocate based on unvalidated input |

For example, a service expects ~20,000 records yet peaks at 21,000. Reserving 20,000 avoids expansion for the first 20,000 items, though upon adding the 20,001st record, capacity growth may still be needed. If forecasting 2 million when reality is 20,000, pre-allocation can waste substantial memory.

**Caveat on limits:** Reserved slots do not necessarily mean the OS has mapped all that region into physical RAM; actual memory usage also depends on the allocator and OS page management. Do not equate **capacity**, requested allocation bytes, and **resident memory** reported by system tools.

### 8.2. Peak memory during expansion

When an array already holding many elements must move to a new region, briefly both the **old region** and **new region** can coexist. Thus **peak memory** can exceed the final capacity figure. Reserving once while the structure is empty can avoid relocation allocations during construction, yet does not guarantee total memory is always lower than without reserve.

If unsure of the record count, estimate via a **trusted bound**, or keep default geometric growth instead of reserving an excessively huge value.

## 9. Crucial counterexample: repeated reserve can turn O(N) into O(N²)

A misguided optimization is calling **reserve(size + 1)** before **every** append:

~~~cpp
std::vector<int> values;
for (int i = 0; i < 10000; ++i) {
    values.reserve(values.size() + 1); // Do not do this.
    values.push_back(i);
}
~~~

In a scenario where the vector sets capacity strictly to the requested level, every iteration can force a new allocation and transfer nearly all old elements. Total work then scales as:

\[
0+1+2+\dots+(N-1)=\frac{N(N-1)}{2}=O(N^2).
\]

This destroys the **geometric expansion** advantage libraries normally implement. The right way when count is known:

~~~cpp
std::vector<int> values;
values.reserve(10000); // Call once before the loop.
for (int i = 0; i < 10000; ++i) {
    values.push_back(i);
}
~~~

If scale is unknown beforehand, usually **let the vector grow capacity automatically**; only re-reserve when a new sufficiently large, well-founded estimate is available, rather than bumping capacity one slot at a time. Calls to reserve with an argument **less than or equal to current capacity** do not force reallocation, yet calling it repeatedly still brings no clear benefit.

## 10. Measuring capacity-growth counts in practice

Timing alone can be noisy due to environmental factors. First, **count how many times capacity grows** when appending a fixed number of elements.

~~~cpp
#include <cstddef>
#include <iostream>
#include <vector>

std::size_t count_growth(std::size_t n, bool preallocate) {
    std::vector<int> data;
    if (preallocate) {
        data.reserve(n);
    }

    std::size_t grows_during_push = 0;
    std::size_t old_capacity = data.capacity();

    for (std::size_t i = 0; i < n; ++i) {
        data.push_back(static_cast<int>(i));
        if (data.capacity() != old_capacity) {
            ++grows_during_push;
            old_capacity = data.capacity();
        }
    }
    return grows_during_push;
}

int main() {
    constexpr std::size_t N = 100000;
    std::cout << "No reserve: " << count_growth(N, false) << '\n';
    std::cout << "Reserve: " << count_growth(N, true) << '\n';
}
~~~

**Contract expectation:** with preallocate = true and N successfully reserved, capacity growths **during the push loop** are 0. With preallocate = false, growth count depends on the library and initial capacity; do not state one fixed number for all platforms.

This metric excludes the allocation **before** the loop when reserve is called. It also does not directly measure moved elements, allocation time, or total peak memory. To evaluate real performance, add reliable timing benchmarks and representative datasets.

### 10.1. Reasonable measurement procedure

1. Pick realistic element counts: small N, medium N, and large N.
2. Use the **same element type**, **same data**, and **same processing policy** for both approaches.
3. Isolate data generation, file opening, or network I/O from array-construction measurements if evaluating reserve separately.
4. Measure **capacity growth count**, **time**, and **memory**, repeating across multiple runs when the environment permits.
5. Test accurate forecast, under-forecast, and over-forecast cases.
6. Verify **final element count and values** in both approaches to ensure optimization preserves semantics.

If the difference is negligible and scale is unstable, adding estimation logic may not be worth the implementation complexity.

## 11. Safety when holding references, pointers, and iterators

In C++, **std::vector** uses contiguous storage. When reserve actually reallocates, **pointers**, **references**, and **iterators** to old elements are all invalidated. A push_back that grows capacity has the same effect.

~~~cpp
std::vector<int> values = {10, 20};
int* old_ptr = &values[0];

values.reserve(100);  // May reallocate.
// Do not use old_ptr after a reserve that reallocated.
int* current_ptr = &values[0];
(void)old_ptr;        // Only for illustration; do not dereference.
(void)current_ptr;
~~~

An invalidated pointer value must not be used to access elements, even though the vector's logical contents stay intact. After an operation that may reallocate, reacquire pointers/iterators from the vector. When stable element addresses across size growths are required, consider another structure or keep **indices/IDs stable per spec**, and check invalidation rules on insert/erase as well.

Reserving sufficient capacity can prevent **reallocation during an append phase**, yet **does not** guarantee that middle insertion/deletion will not invalidate iterators.

## 12. When should reserve be used?

| Scenario | Suggestion | Reason |
| --- | --- | --- |
| Reading a file with metadata giving record count | **Reserve expected count** after bounds checking | Reduces allocations during ingestion loop |
| Building a vector from a collection of known length | **Reserve at least that length** | Nearly exact forecast with low effort |
| Collecting results from multiple sources with known counts | **Reserve estimated total** if reliable enough | Reduces allocations and moves |
| Streaming data with unknown stopping point | **Let library grow automatically** | Geometric growth already has good amortized cost |
| Estimate may be 100x larger than reality | **Do not reserve the full untrusted estimate** | Avoids wasting memory |
| Need n valid elements for immediate indexed access | **Resize or construct enough elements**, not just reserve | Reserve does not increase size |
| Middle insertion/deletion dominates | **Re-evaluate structure or access pattern** | Reserve does not eliminate shifting cost |
| Holding long-lived pointers into vector elements | **Redesign referencing mechanism if needed** | Reserve does not guarantee permanent address stability |

A practical decision combines **expected element count**, **memory limits**, **primary operation type**, **whether elements are expensive to move**, and **latency sensitivity**.

## 13. Applied exercises

### Exercise 1 — Distinguishing size and capacity

A new vector has size = 0, capacity = 0. The program calls reserve(50), then push_back 12 times.

**Question:** After reserve, what is size? After 12 appends, what is size? Can we conclude final capacity is exactly 50?

*Answer hint:* sizes are 0 and 12 respectively; final capacity is **at least 50**, with no requirement to equal exactly 50.

### Exercise 2 — Reserve or resize?

You know you need to compute 200 values from a formula and want to write results directly into positions 0 through 199 of a C++ vector.

**Question:** Should you use reserve(200) and write via the subscript operator, or resize(200) and write? Explain.

*Answer hint:* **resize(200)** creates 200 valid elements for indexed writing. Reserve(200) only ensures capacity; indexed access while size is still 0 is invalid.

### Exercise 3 — Calculating move cost

Suppose a dynamic array starts empty and doubles capacity from 1. When adding 16 elements, expansions move 1, 2, 4, and 8 old elements respectively.

**Question:** How many total old elements are moved? If reserving 16 slots right at the start, during the 16 pushes how many moves remain due to insufficient capacity?

*Answer hint:* Total is **15** moves; with reserve for 16, no moves due to expansion are needed **during the push calls**.

### Exercise 4 — Under-forecasting

Forecast 10,000 records yet receive 14,000. Reserve 10,000 and then append 14,000 elements.

**Question:** Is reserve still useful? Can it avoid every reallocation?

*Answer hint:* Still useful because at least the first 10,000 iterations avoid expanding due to capacity exhaustion. Once exceeding capacity, reallocation can still occur; exact growth counts cannot be stated without knowing library policy.

### Exercise 5 — Anti-pattern

Compare **reserve(N) once before the loop** against **reserve(size + 1) before every push_back**. In a case where each reserve of one extra slot forces reallocation, what is the asymptotic order of total element moves after N appends?

*Answer hint:* One sufficient reserve(N) avoids growth moves during the append phase; growing one slot at a time can require O(N²) total moves.

### Exercise 6 — Memory

An application expects to hold 1,000,000 elements, each array slot directly storing an object of size b bytes.

**Question:** Estimate the minimum storage region for capacity = 1,000,000. Why can't that number be used as the exact RAM reported by the OS for the entire process?

*Answer hint:* Element region is around **1,000,000 × b bytes**; the process also has metadata, other allocations, allocator policies, and OS memory pages.

### Exercise 7 — Cross-language APIs

In Java, call ensureCapacity(500) on an empty ArrayList. In Rust, call reserve(500) on a Vec already having len = 100. In Python, create [None] * 500.

**Question:** Which approach changes size/len? What minimum capacity does Rust guarantee? Why is Python not equivalent?

*Answer hint:* Java ensureCapacity does not change size; Rust reserve(500) does not change len yet guarantees capacity **at least 600**; Python creates 500 real elements.

## 14. Checklist before optimizing with capacity reservation

1. **Is scale known relatively reliably beforehand?** If so, take the count from real data or validated metadata.
2. **Are memory limits sufficient?** Do not allocate from unverified counts or exceed system capabilities.
3. **Do you need capacity or size?** Gradual appending uses reserve; indexed writes to existing elements use resize/element construction.
4. **Is reserve being called too often?** Prefer once before the loop; avoid forcing one-slot increments.
5. **Do you understand the API contract?** Usually capacity is **at least N**, not exact N; Rust reserve takes additional slots.
6. **Are pointers/iterators into the old region kept?** A reserve or append that reallocates can invalidate them.
7. **Are you optimizing the right operation?** Reserve does not eliminate middle insert/delete shifting or value-processing cost.
8. **Have you compared outputs and benchmarked on representative data?** Account for initial allocation, spare memory, and misforecast cases.
9. **Do spare slots need reclaiming after a batch?** Check shrink API contracts; do not assume clear always releases capacity or shrink_to_fit always succeeds.
10. **Are out-of-memory exception constraints handled?** Design sensible recovery when a large region request fails.

## 15. Summary

**Reserving capacity** tells a dynamic array that many elements are about to be added, reducing allocations and element moves during data construction. The most important rule is **reserve only increases storage capacity without creating valid elements**, whereas **resize changes the element count**. With a fairly accurate known element count, a single early reserve is often a worthwhile optimization. When scale is uncertain or memory is tight, default geometric growth still provides **O(1) amortized per append at the end** and may be the better choice.

This mindset also reflects a core principle of **data structures**: optimize only after understanding **size–capacity invariants, frequent operations, analyzed cost types, and memory trade-offs**. That allows making grounded decisions rather than guessing a capacity parameter by intuition.
