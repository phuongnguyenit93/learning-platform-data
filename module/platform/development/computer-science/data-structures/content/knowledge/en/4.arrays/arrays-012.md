# Out-of-Bounds Errors, Off-by-One Bugs, and Confusing Length with the Last Index

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Arrays

## Learning Objectives

After this lesson, you will be able to:

1. Identify **out-of-bounds errors**, **off-by-one bugs**, and equating **length n** with the **last index n − 1**.
2. Derive validity conditions for element reads/writes and for index intervals **[left, right)**.
3. Fix loops, last-element accesses, slicing, and searches so they neither skip elements nor access outside the array.
4. Distinguish how Python and C++ handle invalid indices, especially with **negative indices**, **slicing**, **std::vector::operator[]**, and **std::vector::at**.
5. Use invariants and edge-case test suites to verify correctness while understanding time and space costs of traversal and bounds checks.

## 1. An Invalid Access Can Appear in the Simplest Loop

Suppose scores are stored in order:

~~~text
Array scores:   [ 72 | 85 | 90 | 66 ]
Index:             0    1    2    3
Boundary:        0    1    2    3    4

Length n = 4
Last index = 3 = n - 1
Boundary after last element = 4 = n
~~~

A common bug:

~~~python
scores = [72, 85, 90, 66]
n = len(scores)

# Wrong: range(n + 1) yields indices 0, 1, 2, 3, 4.
for i in range(n + 1):
    print(scores[i])  # i == 4 raises IndexError
~~~

The author wanted to process **n elements** and accidentally ran the loop up to **index n**. Yet in a 0-indexed array, valid elements exist only at **0, 1, ..., n − 1**. The fix:

~~~python
for i in range(n):
    print(scores[i])
~~~

This bug is widespread because two related quantities are not identical: **element count** and **index of the last element**.

## 2. Three Concepts You Must Keep Separate

### 2.1. Length n Is the Element Count

For a 0-indexed array:

| Element Count n | Valid Element Indices | Last Index | Boundary Right After Last |
| ---: | --- | --- | ---: |
| 0 | None | Does not exist | 0 |
| 1 | 0 | 0 | 1 |
| 2 | 0, 1 | 1 | 2 |
| 4 | 0, 1, 2, 3 | 3 | 4 |
| n > 0 | 0 through n − 1 | n − 1 | n |

**Element read/write condition:** 

~~~text
0 <= i < n
~~~

**Last-element existence condition:** 

~~~text
n > 0
Only then may a[n - 1] be read.
~~~

For an empty array, n = 0 and the expression **n − 1 = −1** does not produce a valid "last element" under non-negative indexing rules. In Python, **a[-1]** on an empty list also raises **IndexError**.

### 2.2. Boundary n Is Not Element a[n]

There are **n elements** yet **n + 1 boundaries** from 0 through n. Boundary n is validly used in cases like:

- Describing the full-array segment **[0, n)**.
- Inserting an element at the end of a dynamic array at **insertion position n**.
- Serving as the end of a search range or a "not found" sentinel if specified by the function's contract.
- Indexing **prefix[n]** in a **separate prefix sum array of length n + 1**.

Never infer from those uses that **a[n]** exists in the original array. Every access expression must be checked against **the length of the exact array it indexes**.

### 2.3. Size Differs from Capacity

In a dynamic array, **size** is the number of existing elements; **capacity** is the storage space the structure has reserved before needing expansion.

~~~text
size = 3; capacity = 6

Logical elements:   [A] [B] [C]
Reserved slots:                 [?] [?] [?]
Logical indices:     0   1   2
End boundary:                    3
~~~

Reserved slots do not automatically create elements at indices 3, 4, 5. In C++ **std::vector**, if **v.size() == 3** while **v.capacity() == 6**, reading **v[3]** is still outside the valid element domain.

## 3. What Is an Out-of-Bounds Error?

**Out-of-bounds access** occurs when attempting to read or write an element at a position outside the structure's valid index set. Common causes:

- Using **i = n** to read the last element.
- Using **i = −1** in a language without negative indexing, or accidentally producing a negative index in an algorithm requiring non-negative indices.
- Miscomputing **left**, **right**, **mid**, **offset + count**, or indices after adding/removing elements.
- Treating a search algorithm's return value of **n** as if it were always an element index.
- Using **capacity** instead of **size** as the domain of active elements.

### Consequences Depend on Language and API

| Context | Typical Behavior on Out-of-Range Read | Watch Out For |
| --- | --- | --- |
| **Python list[i]** | Raises **IndexError** if index falls outside Python's accepted range | Negative indices are valid in a separate range, e.g., −1 points to the last element if non-empty |
| **Python list[left:right]** | Many out-of-range endpoints are **clamped/normalized**, yielding a result shorter than expected | Slicing can **mask boundary calculation bugs** |
| **C++ std::vector::at(i)** | Throws **std::out_of_range** when i is invalid | Performs bounds checking on access |
| **C++ std::vector::operator[](i)** | No bounds-check guarantee; invalid i causes **undefined behavior** | You cannot rely on "it seemed to work in testing" to claim correctness |

In some languages or low-level implementations, out-of-bounds access can corrupt memory, return garbage, or crash. In C++, **undefined behavior** further means the compiler owes no specific behavior for an invalid program.

## 4. How Do Off-by-One Bugs Differ from Out-of-Bounds?

**Off-by-one** is a boundary error **off by exactly one position**. It can cause out-of-bounds access, yet **does not always go out of bounds**.

Suppose we want the sum of all four elements:

~~~python
a = [10, 20, 30, 40]
n = len(a)

total = 0
for i in range(n - 1):  # Logic bug: iterates only 0, 1, 2
    total += a[i]

print(total)            # 60, whereas the right answer is 100
~~~

Here no `IndexError` occurs; the program simply **skips the last element**. This is a **silent** off-by-one bug and is often more dangerous than a crash because the output looks plausible.

Correct version:

~~~python
total = 0
for i in range(n):
    total += a[i]

assert total == 100
~~~

| Symptom | Typical Cause | Outcome |
| --- | --- | --- |
| Iterating **0..n** instead of **0..n−1** | Using condition i ≤ n | Touches **a[n]**, can go out of bounds |
| Iterating **0..n−2** instead of **0..n−1** | Using i < n−1 | Skips the last element |
| Taking **[left, right)** yet reading a[right] | Mistaking right for the last element | Reads one extra element, or goes out of bounds when right = n |
| Choosing **[left, right]** yet counting right−left | Forgetting +1 for a closed interval | Undercounts by one element |
| Slicing **a[0:k+1]** when needing first k elements | Confusing count k with last index k | Takes one extra element |

**Core question:** "Is this bound the index of the last included element, or the first boundary **not** included?"

## 5. Half-Open Intervals [left, right) Reduce Errors

For an array of length n, we use the convention:

~~~text
0 <= left <= right <= n
Selected indices: left, left+1, ..., right-1
Selected element count: right - left
~~~

Example:

~~~text
a = [ 4, 8, 12, 16, 20 ]
      0  1   2   3   4     <- element indices

[1, 4)  => indices 1, 2, 3 => [8, 12, 16]
[0, 5)  => entire array    => [4, 8, 12, 16, 20]
[3, 3)  => empty segment   => []
[5, 5)  => empty segment at end boundary
~~~

**right may equal n** because it is a **boundary**, while reading an element `a[i]` still requires **i < n**.

### Converting from Closed to Half-Open Intervals

A specification saying "take elements from index l **through index r inclusive**" means the closed interval **[l, r]**, with **0 ≤ l ≤ r < n**. To express it as a half-open interval, convert to **[l, r + 1)**.

For example, elements from index 2 through index 4 inclusive:

~~~python
a = [10, 20, 30, 40, 50, 60]
l, r_inclusive = 2, 4
segment = a[l:r_inclusive + 1]
assert segment == [30, 40, 50]
~~~

Conversely, if the input is already **right_exclusive = 5**, **do not add 1** again.

### Splitting into Two Segments Without Gaps or Overlaps

For **0 ≤ k ≤ n**, **[0, k)** and **[k, n)** combine into **[0, n)**:

~~~python
a = [10, 20, 30, 40, 50]
k = 2
first = a[:k]        # [10, 20]
second = a[k:]       # [30, 40, 50]
assert first + second == a
~~~

Accidentally writing **a[:k + 1]** and **a[k:]** duplicates the element at index k. Writing **a[:k]** and **a[k + 1:]** skips it.

## 6. Three Loop Patterns That Frequently Cause Bugs

### Pattern 1 — Forward Traversal

~~~python
def print_all(a):
    for i in range(len(a)):  # 0 <= i < n
        print(a[i])
~~~

For an empty array, **range(0)** produces no indices, so no invalid access occurs. For a single-element array, the loop runs once at i = 0.

### Pattern 2 — Reverse Traversal

~~~python
def print_reverse(a):
    n = len(a)
    for i in range(n - 1, -1, -1):
        print(a[i])
~~~

With n = 0, **range(-1, -1, -1)** is empty. With n = 3, the index sequence is **2, 1, 0**.

**C++-specific warning:** With unsigned **std::size_t**, a loop condition like **i >= 0** is always true because i can never be negative. A readable way to avoid underflow is iterating **i** from n down to 1 and accessing **a[i − 1]**:

~~~cpp
#include <cstddef>
#include <vector>

void visit_reverse(const std::vector<int>& a) {
    for (std::size_t i = a.size(); i > 0; --i) {
        int value = a[i - 1];
        // Process value here.
        (void)value;
    }
}
~~~

This loop performs zero accesses when the array is empty and does not rely on representing **−1** in an unsigned integer type.

### Pattern 3 — Traversing a Subarray

~~~python
def sum_range(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid [left, right) for this array")

    total = 0
    for i in range(left, right):
        total += a[i]
    return total


assert sum_range([2, 4, 6, 8], 1, 3) == 10
assert sum_range([2, 4, 6, 8], 4, 4) == 0
~~~

The condition **i < right**, combined with **right ≤ n**, guarantees **i < n**. Changing it to **i ≤ right** includes an index outside the segment—and when **right = n**, that access goes out of bounds.

## 7. Edge Cases: Empty Arrays, Single-Element Arrays, and Negative Indices

### Empty Arrays

~~~python
empty = []
assert len(empty) == 0

# empty[0]        # IndexError
# empty[-1]       # IndexError
assert empty[0:0] == []
~~~

Reading the last element is valid only if at least one element exists:

~~~python
def last_value(a):
    if not a:
        raise ValueError("array must not be empty")
    return a[len(a) - 1]
~~~

Do not assume **n − 1** is always a valid index; that holds only when **n > 0**.

### Single-Element Arrays

~~~python
a = ["only"]
n = len(a)              # 1
assert a[0] == "only"
assert a[n - 1] == "only"
# a[1]                  # IndexError
~~~

The n = 1 case often exposes "missing the last element" bugs because a buggy loop **range(n − 1)** executes zero times.

### Negative Indices in Python

Python supports indexing from the end:

~~~python
a = ["A", "B", "C"]
assert a[-1] == "C"
assert a[-3] == "A"
# a[-4]                 # IndexError
~~~

In Python, integer access indices also include **−n ≤ i < 0**, yet when designing an algorithm around **non-negative indices**, check **0 ≤ i < n**. If a buggy calculation produces **i = −1**, Python can silently return the last element instead of raising an error.

~~~python
def get_at_nonnegative_index(a, i):
    if not (0 <= i < len(a)):
        raise IndexError("nonnegative index out of range")
    return a[i]
~~~

This check is helpful when an algorithm's interface **disallows negative indices**, even if the language supports them.

## 8. Python Slicing Can Mask Out-of-Bounds Bugs

Python's **a[left:right]** excludes the right endpoint, yet many out-of-range endpoints are automatically clamped under slice rules:

~~~python
a = [10, 20, 30]

assert a[0:3] == [10, 20, 30]
assert a[0:100] == [10, 20, 30]  # Raises no error
assert a[100:100] == []          # Raises no error
# a[100]                         # IndexError on element access
~~~

Suppose you want **10 elements** from a list that only has 3. Writing **a[0:10]** returns 3 elements with no exception. That is **valid per Python's API**, yet **wrong per business requirements** if the system requires a full 10 elements.

A slicing helper with explicit contract validation:

~~~python
def strict_slice(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("segment boundaries must satisfy 0 <= left <= right <= n")
    return a[left:right]


assert strict_slice([10, 20, 30], 1, 3) == [20, 30]
# strict_slice([10, 20, 30], 0, 10)  # ValueError
~~~

For **list**, slicing creates **a new list**, taking time and space proportional to the copied elements, typically **O(k)** for segment length k. Checking index bounds via comparisons is **O(1)**; it does not change the asymptotic cost of slicing.

## 9. C++: Bounds Checking and Unsigned Integer Risks

In C++, be especially careful because **std::vector::operator[]** provides no bounds-checking guarantee:

~~~cpp
#include <stdexcept>
#include <vector>

int safe_last(const std::vector<int>& a) {
    if (a.empty()) {
        throw std::invalid_argument("array is empty");
    }
    return a.at(a.size() - 1);
}

int main() {
    std::vector<int> a{10, 20, 30};
    int x = safe_last(a);  // 30
    (void)x;

    // a.at(a.size());    // Throws std::out_of_range.
    // a[a.size()];       // Out-of-bounds access: undefined behavior.
}
~~~

**a.at(i)** checks bounds on access. **a[i]** is fast and common inside loops where index invariants are already established, yet the author must guarantee **i < a.size()**.

### The Underflow Trap with a.size() − 1

**a.size()** has an unsigned type. When `a` is empty, **a.size() − 1** does not become negative mathematically; unsigned subtraction wraps around under modulo arithmetic to a huge value. Indexing with that result is invalid.

The safe pattern always checks **empty()** before reading the last element or last index:

~~~cpp
if (!a.empty()) {
    auto last_index = a.size() - 1;
    int last = a.at(last_index);
    (void)last;
}
~~~

With dynamic arrays, **reserve(capacity)** only preallocates capacity; call **resize(size)** or **push_back/emplace_back** to create elements before accessing them at valid indices.

## 10. Searches Can Return n: Treat It as a Boundary

Some search functions return **n** when an element is not found. This is a convenient convention since n sits right after the last position, yet it is **not a valid element index**.

~~~python
def find_index(a, target):
    for i in range(len(a)):
        if a[i] == target:
            return i
    return len(a)  # sentinel: not found


a = [7, 9, 11]
found = find_index(a, 9)
assert found == 1
assert a[found] == 9

missing = find_index(a, 20)
assert missing == len(a)
# a[missing]  # Wrong: IndexError
~~~

Callers must check before accessing:

~~~python
position = find_index(a, 20)
if position < len(a):
    print("Tìm thấy:", a[position])
else:
    print("Không tìm thấy")
~~~

In C++, **std::lower_bound** returns an **iterator**; if it equals **end()**, that is the past-the-end boundary and **must not be dereferenced**. Converting that iterator to an index follows the same convention where the result may equal n.

### Lower Bound Example with [lo, hi)

On a non-decreasing sorted array, find the first position with value **≥ target**:

~~~python
def lower_bound(a, target):
    lo, hi = 0, len(a)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo


a = [2, 4, 4, 7, 9]
assert lower_bound(a, 4) == 1
assert lower_bound(a, 8) == 4
assert lower_bound(a, 10) == len(a)
assert lower_bound([], 10) == 0
~~~

While the loop runs, **0 ≤ lo ≤ mid < hi ≤ n** because **lo < hi**. Thus **a[mid]** is valid. On termination, the result can be **n**, and callers must verify bounds before reading **a[result]**.

## 11. Invariants Are a Tool for Controlling Bugs

Rather than reading code and seeing if it "looks right", **state what is always true** before every access.

Example summing a half-open segment:

~~~python
def checked_sum(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid interval")

    result = 0
    i = left
    while i < right:
        # When reading a[i]: 0 <= left <= i < right <= n
        result += a[i]
        i += 1
    return result
~~~

We can prove:

1. **Initialization:** i = left. With valid input, **0 ≤ left ≤ i ≤ right ≤ n**.
2. **Maintenance:** Upon entering the loop body, **i < right** implies **0 ≤ i < n**, so reading `a[i]` is safe; after incrementing i, **i ≤ right** holds.
3. **Termination:** When **i = right**, no more elements are read; exactly the indices in **[left, right)** have been processed.

This invariant proves both properties: **no out-of-bounds access** and **no skipped or repeated elements** when advancing i by one each step.

### Technique for Auditing Every Access

For any expression **a[index]**, trace backward:

- Is **n** the length of **that exact array `a`** at the moment of access?
- Before the access, can we prove **0 ≤ index < n**?
- Could **n = 0** occur?
- Is **index** an element index, or a past-the-end boundary?
- Does the loop mutate array length, making an old n or index stale?
- Does the language have different rules for negative indices, slicing, or bounds checks?

## 12. Edge-Case Suite to Catch Bugs Early

A useful test suite should include **zero-element** and **single-element** cases alongside typical arrays:

| Case | Suggested Input | Bug Easily Exposed |
| --- | --- | --- |
| Empty array | **[]** | Reading a[0], a[n−1], reverse loops with unsigned types |
| Single element | **[42]** | Skipping the sole element due to i < n−1 |
| Two elements | **[4, 8]** | Off-by-one boundary between segments |
| Empty segment | **[2, 2)** in non-empty array | Loop still runs once |
| Full array | **[0, n)** | Treating a[n] as the last element |
| Segment ending at n | **[n−1, n)** when n > 0 | Missing the last element |
| Absent search target | **target** not in array | Using sentinel n as an element index |
| Insert/delete changing n | Mutating right before traversal | Keeping a stale index or old length |

Example tests for a range-sum function:

~~~python
assert checked_sum([], 0, 0) == 0
assert checked_sum([42], 0, 1) == 42
assert checked_sum([42], 1, 1) == 0
assert checked_sum([4, 8], 0, 2) == 12
assert checked_sum([4, 8], 1, 2) == 8

try:
    checked_sum([4, 8], 0, 3)
except ValueError:
    pass  # Reject right > n as specified.
else:
    raise AssertionError("Expected invalid interval to be rejected")
~~~

These cases catch fundamental off-by-one errors. In real software, tests should also cover large scales, mutation sequences, and invariants specific to each data structure.

## 13. Workflow for Fixing an Out-of-Bounds or Off-by-One Bug

**Step 1 — Restate the requirement in plain words.** E.g., "visit every element once" or "take from the 3rd element through the 5th element inclusive". Clarify whether the description counts **1-based ordinals** or **0-based indices**.

**Step 2 — Write down n and list existing indices.** For n = 4: elements are 0, 1, 2, 3. Index 4 is a boundary.

**Step 3 — Choose one interval convention.** Prefer **[left, right)**, excluding right. If the input is closed [l, r], convert once to [l, r + 1).

**Step 4 — State the invariant.** E.g., before reading `a[i]`, require **0 ≤ i < n**. For subarrays, inputs must satisfy **0 ≤ left ≤ right ≤ n**.

**Step 5 — Check edge cases.** n = 0, n = 1, left = right, right = n, search result = n, and negative indices per language convention.

**Step 6 — Verify both outputs and errors.** Code that does not crash may still miss elements; check against expected values. If an API must reject invalid inputs, verify it **actually raises an error** rather than silently clamping.

### Practical Example: Taking Exactly k Samples from Position start

Suppose data consists of time-series samples and the caller needs **exactly k samples** starting at index `start`. The contract requires **non-negative start and k** and **start + k ≤ n**.

~~~python
def take_exact_samples(samples, start, count):
    n = len(samples)
    if not (0 <= start <= n and 0 <= count <= n - start):
        raise ValueError("requested samples exceed valid interval")

    end_exclusive = start + count
    return samples[start:end_exclusive]


data = [3.5, 3.6, 3.7, 3.8, 3.9]
assert take_exact_samples(data, 1, 3) == [3.6, 3.7, 3.8]
assert take_exact_samples(data, 5, 0) == []

# take_exact_samples(data, 3, 3)  # ValueError, since 3 + 3 > 5
~~~

The condition **count ≤ n − start** expresses the exact limit, avoiding reliance on Python's slice clamping. Copying the result takes **O(count)** time and **O(count)** list memory; validating input takes only **O(1)** arithmetic and comparisons.

## 14. Self-Check

**Question 1.** Array `a` has n = 6 elements, 0-indexed. What is the last index? Is `a[6]` valid?

**Question 2.** What error does **for i in range(n + 1)** accessing `a[i]` trigger when i reaches n? How do you fix it?

**Question 3.** Does **for i in range(n − 1)** always go out of bounds? How is it wrong if the goal is traversing the whole array?

**Question 4.** For a = [10, 20, 30, 40, 50], which slice retrieves exactly the three elements at indices 1, 2, 3?

**Question 5.** Do **[0, 3)** and **[3, 5)** overlap or skip any index in an array of length 5?

**Question 6.** A `std::vector` has **size = 3** and **capacity = 10**. Can you read `v[7]`? Why or why not?

**Question 7.** Why can Python's **a[0:100]** raise no error when `a` has only three elements? When is that dangerous?

**Question 8.** A function **find_index** returns n when not found. What condition must be checked before using the result p to read `a[p]`?

**Question 9.** For an empty array, why is writing **a[n − 1]** wrong? In C++ with `size_t`, what additional risk occurs?

**Question 10.** State an invariant guaranteeing that a loop traversing **[left, right)** never reads out of bounds.

<details>
<summary>Answer Hints</summary>

1. The last index is **5**; **a[6]** is invalid because 6 is the boundary right after the last element.
2. It is an **out-of-bounds** access caused by an **off-by-one** bug; use **range(n)** to traverse all indices.
3. Not necessarily out of bounds, yet it skips the **last element** when n > 0; for n = 1, it skips the sole element.
4. **a[1:4]**, corresponding to **[1, 4)** and containing 3 elements.
5. No. Together they form **[0, 5)**, with each index 0..4 appearing exactly once.
6. No. Valid elements exist only at indices **0, 1, 2**; capacity is reserved storage, not existing elements.
7. Python slicing clamps endpoints; if a contract requires a full element count without checking, the program can return truncated data silently.
8. Check **0 ≤ p < n** (or **p != n** if the contract guarantees returns only in 0..n).
9. No last index exists when n = 0. With unsigned **size_t**, **n − 1** underflows to a huge value, not −1.
10. Before each read, ensure **0 ≤ left ≤ i < right ≤ n**; this implies **0 ≤ i < n**.

</details>

## Takeaways

For a 0-indexed array of **n** elements, valid elements satisfy **0 ≤ i < n**. Only when **n > 0** does the last index equal **n − 1**; **n** is merely the boundary past the last element, never a position readable via `a[n]`.

**Off-by-one** bugs can cause out-of-bounds accesses or silently drop/add an element. To prevent them, distinguish **length, index, and boundary**, use **[left, right)** consistently, check empty cases, and state invariants before every access. Mastering boundaries ensures correctness and safety for array algorithms and underpins complexity analysis across all other data structures.
