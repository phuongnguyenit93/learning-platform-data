# Length, Valid Indices, and the Half-Open Interval Convention

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Arrays

## Learning Objectives

After this lesson, you will be able to:

1. Determine **array length** and the **valid index** range under 0-based indexing.
2. Distinguish **element indices** from **boundary positions** used for insertion or slicing; recognize language-specific exceptions.
3. Read and write **half-open intervals [left, right)** accurately with the condition **0 ≤ left ≤ right ≤ n**.
4. Derive segment lengths, empty segments, split points, concatenation of adjacent segments, and safe loops.
5. Identify **off-by-one** errors, establish index invariants, and understand the time and space costs of array operations.

## 1. Array Length and 0-Based Indexing

Consider an array of five elements:

~~~text
Index:              0       1       2       3       4
                  +-------+-------+-------+-------+-------+
Value:            |  12   |  25   |  40   |  51   |  68   |
                  +-------+-------+-------+-------+-------+
Boundary:         0       1       2       3       4       5
~~~

The array above has **length n = 5**, yet the last element is at index **n − 1 = 4**. Under 0-based indexing, for an array with n elements:

- The valid element index range is **0, 1, ..., n − 1** if **n > 0**.
- The condition to read or write an element at index **i** is **0 ≤ i < n**.
- **n** is the position **immediately after the last element**, not the index of an (n + 1)-th element.
- If **n = 0**, the array is empty: **there are no valid element indices**, though boundary 0 still exists to describe an empty segment.

Example in Python:

~~~python
values = [12, 25, 40, 51, 68]
n = len(values)               # 5

print(values[0])              # 12: first element
print(values[n - 1])          # 68: last element
# print(values[n])            # IndexError: index 5 does not exist
~~~

**Length** tells you how many elements currently belong to the array; it is not synonymous with the **largest index**. With 0-based indexing and a non-empty array, the largest index is always **n − 1**.

### Length, Capacity, and Allocated Slots

For a **fixed-size array**, the number of element positions is determined by its declaration or allocation. For a **dynamic array**, distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Length/size (n)** | Number of existing logical elements | 5 elements |
| **Capacity (c)** | Number of slots current storage can hold before resizing is needed | May have reserved 8 slots |
| **Valid element indices** | Indices of existing elements | 0, 1, 2, 3, 4 |
| **End boundary** | Position immediately after the last element | 5 |

If a dynamic array has **size = 5, capacity = 8**, that does not mean elements at indices 5, 6, 7 exist. For example, in C++ **std::vector**, using **v[5]** when **v.size() == 5** is an out-of-bounds access, even if **v.capacity() >= 8**.

In Python, **list** is a dynamic array, yet capacity is not exposed as part of the standard list interface. **len(list)** is the logical element count, not a direct measure of reserved memory.

## 2. Element Indices Differ from Boundaries Between Elements

For n elements indexed from 0, there are **n element indices** but **n + 1 boundary positions**:

~~~text
         B0     B1     B2     B3     B4     B5
          |  A   |  B   |  C   |  D   |  E   |
               ^           ^               ^
          element 0    element 2      boundary n=5
~~~

Boundary **i** lies before the element at index i when **i < n**; boundary **n** lies after the last element. This is the basis for describing **insertion**, **splitting**, and **iterating over a subarray**.

### Index Rules by Operation

| Operation | Typical Valid Range | Explanation |
| --- | --- | --- |
| Read element **a[i]** | **0 ≤ i < n** | The element must actually exist |
| Overwrite element **a[i] = x** | **0 ≤ i < n** | Write into a position that already holds an element |
| Insert at boundary position **i** | **0 ≤ i ≤ n** | i = n means appending at the end |
| Select subarray **[left, right)** | **0 ≤ left ≤ right ≤ n** | right may equal n |
| Choose boundary to split array | **0 ≤ mid ≤ n** | Allows one side to be empty |

Example:

~~~python
items = ["A", "B", "C"]       # n = 3

items[2] = "X"                # Valid: overwrite C with X
# items[3] = "D"              # IndexError: index 3 has no element yet

items.insert(3, "D")          # Valid: insert at the end boundary
print(items)                  # ['A', 'B', 'X', 'D']
~~~

**Python API note:** **list.insert(i, x)** accepts both negative i and i greater than the length, clamping or adjusting the insertion position according to Python's rules. The table above describes the **standard index domain in algorithm specifications**, helping you write code with clear conditions. Do not assume every language automatically checks bounds or adjusts indices like Python.

### Negative Indices: A Language-Specific Convention to Recognize

Python allows accessing elements using negative indices: **a[-1]** is the last element, **a[-2]** is the second-to-last element. The corresponding negative index is counted from the end of the list, yet **it does not change the non-negative index domain 0 ≤ i < n** used to prove algorithm correctness.

~~~python
a = [10, 20, 30]
print(a[-1])                   # 30 in Python
# print(a[-4])                 # IndexError
~~~

In C++ with arrays or **std::vector**, negative indices do not mean "counting backward from the end" under the same rule. Therefore, when explaining algorithms in a language-independent manner, you should explicitly specify **non-negative indices**.

## 3. The Half-Open Interval Convention [left, right)

The notation **[left, right)** describes the segment consisting solely of indices:

**left, left + 1, ..., right − 1**.

The bracket **[** means **inclusive of the left endpoint**; the parenthesis **)** means **exclusive of the right endpoint**. It is also called a **left-closed, right-open interval** or **half-open interval**.

For an array of length n, a standard segment satisfies:

~~~text
0 <= left <= right <= n

Indices in segment:    left <= i < right
Elements in segment:   right - left
~~~

Example:

~~~text
Array:          [ 12, 25, 40, 51, 68 ]
Indices:            0   1   2   3   4
Boundaries:      0   1   2   3   4   5

Segment [1, 4):         25, 40, 51
Included indices:         1,  2,  3
Element count:         4 - 1 = 3
Element at index 4 (68) is NOT in the segment.
~~~

Thus **right** is not the last included index. It is the **boundary immediately after the last index**.

### Common Segment Forms

| Segment | Meaning | Element Count |
| --- | --- | ---: |
| **[0, n)** | Entire array | n |
| **[0, k)** | First k elements, with 0 ≤ k ≤ n | k |
| **[k, n)** | Elements from index k to the end | n − k |
| **[i, i + 1)** | Single element at index i, with 0 ≤ i < n | 1 |
| **[k, k)** | Empty segment at boundary k | 0 |
| **[n, n)** | Empty segment at the end of the array | 0 |

**An empty segment is valid**, requiring no special-case exception. When **left = right**, the segment length is 0; when **n = 0**, the entire array is simply **[0, 0)**.

## 4. Why Are Half-Open Intervals Easy to Use?

### 4.1. Length Formula Needs No Plus One

For a valid half-open interval, the length is exactly **right − left**.

Compare with a closed interval **[left, right]** that includes both endpoints: if **left ≤ right**, the element count is **right − left + 1**. Moreover, representing an empty segment with a closed interval requires an extra convention; whereas **[k, k)** expresses an empty segment directly.

For example, the segment from index 2 through 6 **inclusive of both endpoints** has 5 elements. Converted to a half-open interval, we write **[2, 7)** and still get 7 − 2 = 5 elements.

### 4.2. Two Adjacent Segments Fit Together Seamlessly

Splitting the entire array at boundary k:

~~~text
[0, k)             [k, n)
|------------------|------------------|
0                  k                  n
~~~

The two segments **do not overlap** and **miss no** elements. Every valid index i belongs to exactly one of the two segments.

~~~python
data = [5, 10, 15, 20, 25, 30]
k = 2

left_part = data[0:k]          # [5, 10]
right_part = data[k:len(data)] # [15, 20, 25, 30]
assert left_part + right_part == data
~~~

The cases **k = 0** or **k = n** remain valid: one side is simply an empty segment.

### 4.3. Segment Concatenation Has a Simple Formula

With **0 ≤ a ≤ b ≤ c ≤ n**:

- Segment **[a, b)** contains b − a elements.
- Segment **[b, c)** contains c − b elements.
- Concatenating the two adjacent segments yields exactly **[a, c)** with total element count **(b − a) + (c − b) = c − a**.

This property is convenient when partitioning work into independent segments, batch processing data, and proving that each element is processed exactly once.

### 4.4. Works Even When the Endpoint Equals n

There is no need to represent "an element at index n"; we only need **boundary n**. Therefore, the full-array segment **[0, n)** is always meaningful, even for an empty array.

## 5. Writing Loops Using Half-Open Bounds

The key rule is: **iterate over every index in [left, right) using the condition i < right**.

~~~python
def print_segment(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid half-open interval")

    for i in range(left, right):
        print(a[i])


print_segment([10, 20, 30, 40], 1, 3)
# 20
# 30
~~~

In Python, **range(left, right)** defaults to step +1 and produces the index sequence **left, ..., right − 1**; it **does not** include right. As long as **0 ≤ left ≤ right ≤ n** holds, every **a[i]** access in the loop is valid.

### Using Invariants to Prove No Out-of-Bounds Access

Before each access inside the loop:

~~~text
0 <= left <= i < right <= n
~~~

This immediately implies **0 ≤ i < n**, which is the required condition for indexed access.

If using a **while** loop:

~~~python
def sum_segment(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid half-open interval")

    total = 0
    i = left
    while i < right:
        total += a[i]
        i += 1
    return total


assert sum_segment([2, 4, 6, 8], 1, 3) == 10   # 4 + 6
assert sum_segment([2, 4, 6, 8], 4, 4) == 0    # empty segment
~~~

**The loop invariant** can be stated as follows: before each condition check, **left ≤ i ≤ right**, and **total** equals the sum of elements with indices in **[left, i)**. Upon termination, **i = right**, so total equals the sum over **[left, right)**.

Accessing each element is **O(1)** in the random-access array model; the algorithm summing a segment of length k = right − left elements takes **O(k)** time and **O(1)** auxiliary space.

## 6. Slicing in Python and the Limits of Specifications

Python supports **a[left:right]** using the left-inclusive, right-exclusive convention:

~~~python
a = ["A", "B", "C", "D", "E"]

assert a[0:5] == a             # [0, n): entire array
assert a[1:4] == ["B", "C", "D"]
assert a[2:2] == []            # empty segment
assert a[:3] == ["A", "B", "C"]
assert a[3:] == ["D", "E"]
assert a[:] == a               # same element values
~~~

For **list**, slicing like **a[left:right]** typically creates a **new list** holding references to the selected elements; it does not automatically deep-copy each object. Therefore:

- Accessing one element **a[i]** is typically **O(1)**.
- Creating a copy of a k-element segment via **a[left:right]** takes **O(k)** time and **O(k)** memory for the new list (excluding memory of referenced objects).
- Modifying the structure of the new list does not automatically modify the structure of the old list, but if both lists hold references to **the same mutable object**, mutating that object's contents is visible from both.

**Important:** Python slicing **clamps/normalizes** many out-of-range endpoints instead of raising an error like single-element access:

~~~python
a = [10, 20, 30]

assert a[0:100] == [10, 20, 30] # Python clamps endpoint exceeding n
assert a[100:100] == []         # Both boundaries exceeding n also yield empty list
# a[100]                        # Element access raises IndexError
~~~

However, in an API designed to accept a **valid array segment**, you should explicitly check **0 ≤ left ≤ right ≤ n** if you want to **reject invalid inputs**. Relying purely on slicing syntax can mask bugs in computing `right`.

In addition, Python offers slicing with steps and negative indices, such as **a[::-1]**, with its own rules. This lesson focuses on **half-open segments with step +1 and non-negative endpoints** so that invariants and length formulas apply directly.

## 7. Distinguishing Array Operations from Boundary Arithmetic

Half-open intervals specify **which segment is selected**, but do not themselves determine the cost of updating data.

| Common Dynamic Array Operation | Typical Time | Notes |
| --- | --- | --- |
| Get maintained length | **O(1)** | E.g., **len(list)**, **vector.size()** |
| Read/write element at valid index | **O(1)** | Known-position access |
| Traverse segment **[left, right)** | **O(right − left)** | Visits each element once |
| Slice and copy k-element segment | **O(k)** | List slicing creates a new list |
| Insert/delete at beginning or middle | **O(n)** in general | May need to shift subsequent elements |
| Append to end of dynamic array | **O(1) amortized** | Occasionally must resize and copy, taking O(n) |
| Delete segment **[left, right)** in dynamic array | Possibly **O(n)** | Must shift remaining elements |

Example:

~~~python
numbers = [10, 20, 30, 40]
n = len(numbers)               # 4

numbers.insert(n, 50)          # Insert at end boundary: [10, 20, 30, 40, 50]
numbers[1:3] = [21, 31]        # Replace segment [1, 3): [10, 21, 31, 40, 50]
del numbers[2:4]               # Delete indices 2, 3: [10, 21, 50]
~~~

**Note:** Slice assignment in Python allows the number of replacement elements to differ from the number of deleted elements, changing the list's length. After an insertion or deletion, you must **update n = len(a)** or read the new length directly, avoiding boundaries derived from the old length.

For fixed-size arrays, insertion/deletion may not be directly supported; algorithms must use another container or shift data within preallocated memory.

## 8. Application: Range Sums via a Prefix Sum Array

Suppose we have n elements **a[0], ..., a[n − 1]** and need to answer many sum queries over segments **[left, right)**. Summing by traversal takes **O(right − left)** per query. We can trade memory for faster queries using a **prefix sum array**.

Definition:

~~~text
prefix[0] = 0
prefix[k] = a[0] + a[1] + ... + a[k-1]    for 1 <= k <= n

len(prefix) = n + 1
sum([left, right)) = prefix[right] - prefix[left]
~~~

The `prefix` array has **n + 1 elements**, because it stores results at all **n + 1 boundaries** of the original array. This is an important example showing that **n is an invalid index in `a`** yet **a valid index in `prefix`**.

~~~python
def build_prefix(a):
    prefix = [0]
    for x in a:
        prefix.append(prefix[-1] + x)
    return prefix


def range_sum(prefix, left, right):
    n = len(prefix) - 1
    if not (0 <= left <= right <= n):
        raise ValueError("invalid half-open interval")
    return prefix[right] - prefix[left]


a = [3, 1, 4, 1, 5]
prefix = build_prefix(a)        # [0, 3, 4, 8, 9, 14]

assert range_sum(prefix, 1, 4) == 6  # 1 + 4 + 1
assert range_sum(prefix, 0, 5) == 14 # entire array
assert range_sum(prefix, 3, 3) == 0  # empty segment
~~~

**Explaining the subtraction:** `prefix[right]` is the sum of **[0, right)**; `prefix[left]` is the sum of **[0, left)**. Taking their difference cancels the prefix, leaving only **[left, right)**.

**Cost:** Building `prefix` from n elements takes **O(n)** time and **O(n)** auxiliary space. Each valid query thereafter takes **O(1)** time. This approach suits workloads with **many queries** and infrequent array modifications. If original elements are updated frequently, a simple prefix array may have to recompute subsequent sums; consider update/query structures like a Fenwick tree or segment tree in advanced study.

## 9. Application: Boundaries in Binary Search

Half-open intervals also represent the **unprocessed search range**. Suppose an array is **sorted in ascending order** and we need the **first index with value ≥ target** (lower bound). If no element satisfies this, return **n**.

~~~python
def lower_bound(a, target):
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo


arr = [2, 4, 4, 7, 9]
assert lower_bound(arr, 4) == 1
assert lower_bound(arr, 6) == 3
assert lower_bound(arr, 10) == len(arr)  # no value >= 10
assert lower_bound([], 5) == 0
~~~

In every iteration, **[lo, hi)** is the range that may still contain the answer. While **lo < hi**, we have **0 ≤ lo ≤ mid < hi ≤ n**, so accessing **a[mid]** is valid. After each comparison, the interval shrinks while preserving candidates; when **lo = hi**, that is the boundary sought.

The algorithm takes **O(log n)** time on an array supporting O(1) indexed access, and **O(1)** auxiliary space. This example highlights that **n can be a valid boundary result**, but if the function returns n you must not read **a[n]**.

## 10. Common Off-by-One Errors

**Off-by-one** is a boundary error off by exactly one unit: missing the last element, reading out of bounds, or miscounting elements.

### Error 1 — Using i ≤ n to Traverse n Elements

~~~python
a = [7, 8, 9]
n = len(a)

# Wrong: when i == 3, a[3] does not exist.
# for i in range(n + 1):
#     print(a[i])

# Right:
for i in range(n):
    print(a[i])
~~~

### Error 2 — Forgetting the Right Endpoint Is Excluded

~~~python
a = [10, 20, 30, 40]

print(a[1:3])                  # [20, 30], does NOT include 40
print(a[1:4])                  # [20, 30, 40]
~~~

If asked to "take from index 1 **through index 3 inclusive**", the corresponding half-open interval is **[1, 4)**. Do not add one again if the right index is already specified as **exclusive**.

### Error 3 — Using a[n] as the Last Element

~~~python
a = [5, 6, 7]

last = a[len(a) - 1]           # 7, safe only when a is non-empty
# end = a[len(a)]              # Wrong: n is the end boundary, not an element
~~~

If the array might be empty, check first:

~~~python
def last_or_none(a):
    if len(a) == 0:
        return None
    return a[len(a) - 1]
~~~

In this example, returning **None** when empty is a convention of our custom function; if the list is allowed to store `None` as real data, callers should pick a different result representation to distinguish the two cases.

### Error 4 — Mixing Closed and Half-Open Conventions

~~~text
Closed interval:     [left, right]  => includes right, count right-left+1
Half-open interval:  [left, right)  => excludes right, count right-left
~~~

Pick **one consistent convention** in an API, document it with parameter names like **start_inclusive** and **end_exclusive** when needed, and convert only once at the boundary between APIs with different conventions.

### Error 5 — Assuming Slicing Validates Input

~~~python
a = [1, 2, 3]

print(a[0:999])                # [1, 2, 3], Python raises no error
~~~

If 999 is the result of a buggy calculation, the returned slice still looks plausible. For functions requiring a strict contract, check **0 ≤ left ≤ right ≤ n** before slicing.

### Error 6 — Forgetting to Update Length When Mutating the Array

~~~python
a = ["A", "B"]
n = len(a)                    # 2
a.append("C")

# Old n no longer equals len(a) and could miss C.
for i in range(len(a)):
    print(a[i])
~~~

In complex algorithms that insert/delete during traversal, loop conditions and invariants must be redesigned. Do not assume old indices still point to the same elements after array shifting.

## 11. Workflow for Choosing Boundaries in Exercises

1. **Determine n:** How many elements does the array have? Does n change during the algorithm?
2. **Determine the indexing system:** 0-based or 1-based? Are language-specific negative indices used?
3. **Write validity conditions:** For read/write, **0 ≤ i < n**; for segments, **0 ≤ left ≤ right ≤ n**; for boundary insertion, **0 ≤ i ≤ n**.
4. **State endpoint meaning clearly:** The segment includes left, excludes right; element count is **right − left**.
5. **Check edge cases:** n = 0, n = 1, left = right, left = 0, right = n; for search, also check when the answer is n.
6. **Check costs:** Traversing k elements is O(k); slicing may copy O(k); inserting/deleting in the middle of a dynamic array can be O(n).

### Practical Example: Offset-Based Pagination

Suppose there are n records and each page displays k records (k > 0), with 0-based **page** number:

~~~text
left  = page * k
right = min(left + k, n)
Non-empty valid page when 0 <= left < n.
Page segment is [left, right).
~~~

~~~python
def get_page(items, page, page_size):
    if page < 0 or page_size <= 0:
        raise ValueError("invalid page or page size")

    n = len(items)
    left = page * page_size
    if left >= n:
        return []              # page outside data range
    right = min(left + page_size, n)
    return items[left:right]


data = list(range(11))
assert get_page(data, 0, 4) == [0, 1, 2, 3]
assert get_page(data, 1, 4) == [4, 5, 6, 7]
assert get_page(data, 2, 4) == [8, 9, 10]
assert get_page(data, 3, 4) == []
~~~

The formula **[page × k, min((page + 1) × k, n))** prevents pages from overlapping or skipping records. The last page can be shorter than k, and for an out-of-range page the example function returns an empty list per its chosen contract.

## 12. Self-Check

**Question 1.** An array has n = 7 elements, 0-indexed. What are the smallest and largest valid element indices? What is the end boundary value?

**Question 2.** For a = [10, 20, 30, 40, 50, 60], which elements does segment **[2, 5)** contain, and how long is it?

**Question 3.** For n = 5, which of the segments **[0, 5)**, **[3, 3)**, **[4, 6)**, **[5, 5)**, **[3, 2)** are valid?

**Question 4.** Why is **a[n]** invalid when reading an element, while **a.insert(n, x)** can be valid and **prefix[n]** is valid?

**Question 5.** Split an array of length n = 9 at k = 4. Write the two half-open segments and the element count of each.

**Question 6.** Under what invariant is the loop **for i in range(left, right)** guaranteed not to read out of bounds?

**Question 7.** An array has 100 elements. If you need 10 elements starting at index 30, what half-open interval should you use?

**Question 8.** A list has size = 5 and capacity = 12. Can you access the element at index 9? If you want to append at the end, what is the insertion boundary?

**Question 9.** If `prefix[k]` is the sum of **[0, k)**, write the formula for the sum of **[left, right)** and explain why `prefix` must have n + 1 elements.

<details>
<summary>Answer Hints</summary>

1. Smallest is **0**, largest is **6**; the end boundary is **7**.
2. Indices 2, 3, 4 correspond to values **30, 40, 50**; length **5 − 2 = 3**.
3. Valid: **[0, 5)**, **[3, 3)**, **[5, 5)**. Invalid: **[4, 6)** because right > n, **[3, 2)** because left > right.
4. **a[n]** tries to read a non-existent element. **insert(n, x)** inserts at the end boundary. The **prefix** array actually has **n + 1** created elements, so index n of `prefix` falls within the valid range **0..n**.
5. **[0, 4)** has 4 elements; **[4, 9)** has 5 elements.
6. **0 ≤ left ≤ right ≤ n**. Iterating with **left ≤ i < right** implies **0 ≤ i < n**.
7. **[30, 40)**, containing indices 30 through 39.
8. No. Size = 5 only has elements at indices 0..4; capacity does not turn unused slots into elements. The end insertion position is **5**.
9. **prefix[right] − prefix[left]**. `prefix` needs to store sums at all boundaries **0, 1, ..., n**, comprising **n + 1** values.

</details>

## Takeaways

For a 0-indexed array with **n** elements and non-negative indices, **valid element indices** satisfy **0 ≤ i < n**, while a **segment boundary** may take the value **n**. The half-open interval **[left, right)** includes left and excludes right, has length **right − left**, allows empty segments, and enables non-overlapping splitting and concatenation.

This convention appears constantly in array traversal, slicing, prefix sums, binary search, and pagination. Always verify **boundary invariants**, distinguish **length/size** from **capacity**, and account for array operation costs when choosing the right data organization for a problem.
