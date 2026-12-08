# Arrays and Index-Based Element Access

## 1. What Is an Array and Why Does It Appear Everywhere?

Suppose a learning platform stores scores from 5 quiz attempts:

~~~text
Position (index)   0    1    2    3    4
Score (value)     80   65   90   75   95
~~~

If we want to get the third score, we do not need to search sequentially from the beginning. We only need to know the element's position and access it by **index**: `scores[2]` has the value 90 in a 0-indexed language.

An **array** is a data structure that stores a sequence of elements at ordered positions. Each position has an **index**; the index identifies which element to read or update. Under the standard array model in random-access memory, reading or writing an element at a valid index has **O(1)** cost in the number of elements, because there is no need to traverse the elements preceding it.

This is one of the most foundational data structures in computer science. Arrays appear in:

- Lists of scores, lesson durations, and learner progress.
- Arrays of numbers for sorting, searching, summing, and statistics.
- Operating system and network send/receive data buffers.
- Image memory, audio buffers, data tables, and vectors in scientific computing.
- The internal representation of other data structures such as **stack**, **heap**, **hash table**, and **dynamic array**.

This lesson belongs to the **Data Structures** chapter of the computer science fundamentals module: we connect information representation, algorithms, and complexity analysis with how real programs access RAM, CPU cache, and application data.

**After this lesson, learners can** determine valid indices, explain the address formula, analyze the complexity of reading/writing/inserting/deleting, distinguish fixed and dynamic arrays, handle 2D arrays, find out-of-bounds bugs, and choose appropriate data traversal methods.

### 1.1. "Array" Has Multiple Representations Across Programming Languages

It is necessary to distinguish the **abstract model** from the **implementation**:

- In C, an array of type `int a[5]` has 5 `int` elements stored contiguously in memory according to C's representation.
- In Python, `list` is a **mutable dynamic sequence**, typically implemented as a contiguous array of **references to objects**, not necessarily storing integer objects directly in consecutive slots.
- In Java, an array of type `int[]` has a fixed length, elements are accessed by index, and the JVM performs bounds checking.
- A specialized numeric array, such as a *typed array*, stores elements with a specific type and size, close to the contiguous memory model.

Therefore, the statement "every array directly contains same-sized values lying next to each other" is only true for **certain representations**, not for every structure that supports the `a[i]` syntax.

## 2. Index: The Position of an Element, Not Its Value

For a 0-indexed array of `n` elements:

\[
a=[a_0,a_1,\ldots,a_{n-1}].
\]

The **valid index domain** is:

\[
0\le i<n.
\]

In the example:

~~~text
a = [12, 7, 20, 7]
     |   |   |  |
i =  0   1   2  3
~~~

- `a[0]` is **12**, the first element.
- `a[1]` is **7**, the second element.
- `a[3]` is **7**, the last element.
- `a[4]` **does not exist** when `n=4`.
- The value 7 appears at **two different indices**: 1 and 3.

An **index** is the position in the sequence, whereas a **value** is the data stored at that position. The two concepts must not be conflated.

### 2.1. Why Do Many Languages Use 0-Based Indexing?

In the contiguous storage model, the first element has an *offset* of 0 from the starting address of the array. The `i`-th element is exactly `i` elements away from the start of the array, so starting indices at 0 aligns directly with offset calculation.

Some languages and APIs allow indexing to start at 1 or another bound. Therefore, **0-based indexing is a very common convention rather than a mandatory rule of every language**.

### 2.2. Length and the Last Index

For `n>0`, the last index is `n−1`. For an empty array `n=0`, **there are no valid indices**.

| Length n | Valid indices | Last index |
| ---: | --- | --- |
| 0 | None | Does not exist |
| 1 | 0 | 0 |
| 3 | 0, 1, 2 | 2 |
| 5 | 0, 1, 2, 3, 4 | 4 |

A common *off-by-one* bug is using `i≤n` in a loop that accesses `a[i]`, causing the final iteration to attempt to read `a[n]`, which is out of bounds.

## 3. Why Can Index-Based Access Be O(1)?

Consider a **homogeneous** array whose elements each have width `w` bytes, stored contiguously, starting at memory address `B`.

The address of the `i`-th element is calculated as:

\[
\operatorname{addr}(a[i])=B+i\cdot w.
\]

For illustration, suppose `B=1000` and each element is 4 bytes wide:

| Index i | Hypothetical address | Value |
| ---: | ---: | ---: |
| 0 | 1000 | 12 |
| 1 | 1004 | 7 |
| 2 | 1008 | 20 |
| 3 | 1012 | 7 |

To access the 3rd element in ordinary counting, i.e., `i=2`, we compute `1000+2×4=1008`. There is no need to read cells 1000 and 1004 sequentially before reaching 1008.

### 3.1. What Exactly Is "O(1)" Saying?

In the basic RAM model, the operations of:

1. Computing `B+i×w`.
2. Reading or writing a memory cell containing a fixed-size element.

are considered a constant number of operations that **do not grow with n**. Thus:

\[
T_{\text{access}}(n)=O(1).
\]

Keep the conclusion within its proper scope:

- This is the **cost of accessing a valid position**, not the cost of **finding the position of a value**.
- Real CPUs have caches, virtual memory, page faults, and latency differences, so O(1) does not mean **every read takes the exact same number of nanoseconds**.
- If an element is a large object or a reference to complex data, **deeply reading/writing into the object** can have different costs.
- An element assignment may trigger additional runtime operations in memory-managed languages; standard O(1) analysis refers to position access in the sequence model.

### 3.2. Distinguishing Access from Search

Given:

~~~text
a = [12, 7, 20, 7]
~~~

- **Access index 2:** position is already known, read `a[2]` directly → 20, **O(1)**.
- **Search for value 20:** must determine where that value is; on an unsorted array, linear traversal has worst-case **O(n)**.
- **Search for value 7:** may first be found at index 1, but finding **all** occurrences may still require scanning the entire array.
- **Binary search:** if the array is **sorted** and satisfies comparison conditions, the position can be determined in **O(log n)** comparisons.

The array structure enables random access; it **does not automatically turn every kind of search into O(1)**.

## 4. Read and Write Operations: Value, Position, and Mutability

For a mutable array, we have two basic operations:

\[
\operatorname{get}(a,i)\longrightarrow a[i],
\]

\[
\operatorname{set}(a,i,v):\ a[i]\leftarrow v.
\]

Suppose array `a=[8,6,9]`. The assignment `a[1]=10` transforms the array into `[8,10,9]`. **The number of elements does not change**; only the value at position 1 changes.

In contrast, **inserting a new element** at position 1 increases the length; subsequent elements typically must shift positions. These two operations have **different costs**.

### 4.1. Python Example

~~~python
scores = [80, 65, 90, 75, 95]

print(scores[0])    # 80
print(scores[2])    # 90
print(len(scores))  # 5

scores[1] = 70
print(scores)       # [80, 70, 90, 75, 95]
~~~

If accessing beyond the positive bound:

~~~python
scores = [80, 65, 90]
# print(scores[3])  # IndexError
~~~

Python also supports **negative indexing**:

~~~python
scores = [80, 65, 90]
print(scores[-1])  # 90, last element
print(scores[-2])  # 65
~~~

This is **Python-specific sequence semantics**: index `−1` refers to the last element. Do not apply this rule to C arrays; negative indices in raw array access can lead to undefined behavior.

### 4.2. Validating Indices Before Access

A Python API may intentionally accept only **non-negative indices**, even though `list` allows negative indices by default:

~~~python
def lay_theo_vi_tri(a: list[int], i: int) -> int:
    if not isinstance(i, int) or isinstance(i, bool):
        raise TypeError("Index must be an integer")
    if not (0 <= i < len(a)):
        raise IndexError("Index outside [0, len(a))")
    return a[i]


print(lay_theo_vi_tri([5, 8, 13], 1))  # 8
~~~

What matters is the **function's contract**: if indexing from the front is required, negative indices can be rejected; if Python-like behavior is desired, they can be supported, provided they are clearly specified.

### 4.3. Arrays in C and Element Size

~~~c
#include <stdio.h>

int main(void) {
    int a[4] = {12, 7, 20, 7};

    printf("%d\n", a[0]);  /* 12 */
    printf("%d\n", a[2]);  /* 20 */

    a[1] = 10;
    printf("%d\n", a[1]);  /* 10 */

    size_t n = sizeof(a) / sizeof(a[0]);
    printf("%zu\n", n);    /* 4 */

    return 0;
}
~~~

In this context, `sizeof(a)/sizeof(a[0])` gives the number of elements because `a` is an **actual array in the declaration scope**, not a pointer parameter of a function.

In C, the expression `a[i]` is equivalent in access semantics to `*(a+i)` when the index is valid; however, **out-of-bounds access** is **undefined behavior**. The machine might not report an error, might read wrong data, or might crash; **never rely on a program "still running" to consider it correct**.

### 4.4. Length Does Not Automatically Travel with a Pointer in C

~~~c
int sum_array(const int *a, size_t n) {
    int total = 0;
    for (size_t i = 0; i < n; ++i) {
        total += a[i];
    }
    return total;
}
~~~

The function must receive `n` separately because the parameter `const int *a` does not carry the element count. In this example, one must also ensure:

- `a` points to a region containing at least `n` valid `int` elements.
- The sum does not exceed the `int` range if signed integer overflow is to be avoided.
- No invalid concurrent access mutates the data during traversal.

An array does not automatically guarantee those conditions just because the `a[i]` syntax is concise.

## 5. Array Traversal: Going from One Element to the Whole Sequence

Even though fetching `a[i]` is O(1), **processing every element** typically requires O(n) operations.

### 5.1. Looping from 0 to n−1

~~~python
a = [12, 7, 20, 7]
n = len(a)

for i in range(n):
    print(i, a[i])
~~~

`range(n)` generates indices `0,1,\ldots,n−1`, matching the valid domain. Each iteration performs one indexed read, so total time is:

\[
T(n)=c\cdot n+O(1)=O(n).
\]

A manual variant:

~~~python
i = 0
while i < len(a):
    print(a[i])
    i += 1
~~~

The condition **`i<len(a)`** is essential. Writing `i<=len(a)` causes the last iteration to try reading `a[n]` and raises `IndexError`.

### 5.2. Iterating Directly Over Values vs. Iterating with Indices

If the position is not needed, direct iteration is usually clearer:

~~~python
for value in a:
    print(value)
~~~

If both position and value are needed:

~~~python
for i, value in enumerate(a):
    print(f"Position {i}: {value}")
~~~

It is not always necessary to write `range(len(a))`. Choose a traversal style that accurately reflects the **specification**: whether you need values, indices, or in-place array updates.

### 5.3. Loop Invariant When Summing

~~~python
def sum_ints(a: list[int]) -> int:
    total = 0
    i = 0
    while i < len(a):
        total += a[i]
        i += 1
    return total
~~~

For a finite array not modified during execution, the invariant at the start of each iteration is:

\[
0\le i\le n
\quad\land\quad
total=\sum_{j=0}^{i-1}a[j].
\]

- Initially `i=0`, the empty sum equals 0.
- Each iteration adds `a[i]` and then increments `i`, so the invariant continues to hold.
- When the loop terminates, `i=n`, implying `total=\sum_{j=0}^{n-1}a[j]`.
- The quantity `n-i` is a non-negative integer that decreases at each step, so the loop terminates.

This is the bridge between **array access**, **invariant thinking**, and **proving program correctness**.

### 5.4. Multiple Accesses Do Not Imply the Same Complexity

~~~python
a = [1, 2, 3, 4]
for i in range(len(a)):
    print(a[i])       # O(n) reads in total
~~~

Whereas:

~~~python
a = [1, 2, 3, 4]
for i in range(len(a)):
    for j in range(len(a)):
        print(a[i], a[j])  # O(n^2) index pairs
~~~

Each `a[i]` or `a[j]` access is O(1), but the **number** of accesses can be `n` or `n^2`. Complexity analysis must count all operations executed, not just the cost of an individual line.

## 6. Contiguous Arrays and Memory Locality

A major advantage of a contiguous fixed-element array is **spatial locality**.

CPUs typically load data by **cache line**, rather than fetching individual bytes independently. When accessing consecutive elements, multiple adjacent elements may be preloaded or share data already present in the cache.

### 6.1. Why Is Sequential Traversal Usually Fast?

Suppose each element is 4 bytes and a cache line holds 64 bytes. In an ideal model, one cache line can hold about:

\[
64/4=16
\]

consecutive elements, if properly aligned. Traversing `a[0],a[1],\ldots` can leverage data already brought into cache as well as hardware **prefetch**.

Conversely, traversing scattered indices across a very large array can cause significantly more cache misses.

This is why arrays and vectors are often well-suited for processing large volumes of data, even when another structure also has linear theoretical complexity.

### 6.2. Caveats to Cache Observations

- Cache line size depends on the architecture.
- A Python `list` typically has contiguous **references**, but the objects those references point to may reside at dispersed memory locations.
- Object layout, branch prediction, allocators, virtual memory, and many other factors can affect performance.
- If the per-element operation is a very expensive computation, the benefit of contiguous access may not dominate total runtime.

**Big-O** and **actual memory performance** are two complementary perspectives: both are needed when designing efficient applications.

## 7. Fixed Arrays vs. Dynamic Arrays: Length Differs from Capacity

### 7.1. Fixed-Length Arrays

A **fixed array** typically has its element count determined at creation and does not automatically add slots. For example, `int a[4]` in C has exactly four elements for the lifetime of the object. To store more, the program needs a larger buffer or a different structure.

### 7.2. Dynamic Arrays

A **dynamic array** supports adding/removing elements at runtime. Two quantities must be distinguished:

- **length / size:** the number of meaningful elements currently in the sequence.
- **capacity:** the number of element slots the allocated storage can hold **before needing reallocation**.

Illustration:

~~~text
length = 3
capacity = 6

Used:         [A][B][C]
Unused:                 [_][_][_]
               0  1  2  3  4  5
~~~

The unused region does not contain valid elements accessible as sequence items: `a[4]` is still **out of length bounds** even though capacity has room.

Python `list`, C++ `std::vector`, and many dynamic list implementations use an over-allocation strategy to reduce the number of allocations during `append`. The exact capacity growth strategy is an **implementation/runtime detail**; do not assume every language always doubles capacity exactly.

### 7.3. When Capacity Is Full

Suppose the current buffer has capacity 4 and holds 4 elements. When adding a 5th element, a dynamic array implementation can:

1. Allocate a sufficiently larger new buffer.
2. Copy or move the old elements/references to the new buffer.
3. Add the new element.
4. Free the old buffer when appropriate.

Therefore, a **single append** can cost `O(n)` when `n` elements must be copied. However, many consecutive appends can achieve **O(1) amortized cost per append**, if the growth strategy satisfies appropriate assumptions.

### 7.4. Amortized Cost with Geometric Growth

Consider a simple model: initial capacity 1, and **double capacity** whenever full.

While adding `n` elements, the capacity expansions may copy:

\[
1+2+4+\cdots+2^k<2n
\]

old elements, where `2^k` is the largest old capacity prior to reaching `n` elements.

In addition to copying operations, there are `n` writes for the new elements. Total work in the model:

\[
O(n)+O(n)=O(n).
\]

Thus `n` appends have **O(n) total cost**, corresponding to **O(1) amortized per append**.

**"O(1) amortized" does not mean every append is O(1) worst-case.** An append that triggers resizing can still move a lot of data. Amortization is a guarantee over the **total cost across a sequence of operations**, not a probability distribution of individual operation runtimes.

### 7.5. Dynamic Arrays Are Not Free

Dynamic arrays may hold unused spare capacity, increasing RAM consumption. When storage is reallocated, slot addresses can change; pointers/iterators/references to storage positions must obey the validity rules of the language and container.

For example, in C++ `std::vector`, reallocation can **invalidate iterators and references** to prior elements. In Python, a `list` holds references to objects, so a Python reference to the **object itself** does not have the same semantics as a C++ pointer to an internal slot of a vector.

## 8. Read, Search, Insert, Delete: Operation Complexity Table

For a fixed-size-element contiguous array, or a dynamic array with random access, typical costs are:

| Operation | Typical cost | Reason |
| --- | --- | --- |
| Read `a[i]` when `i` is valid | **O(1)** | Direct offset computation or reference slot lookup |
| Assign `a[i]=x` | **O(1)** at position level | No need to shift other elements |
| Get stored length | **O(1)** | Container typically maintains a `length` field |
| Traverse all `n` elements | **O(n)** | Must inspect each element |
| Search for value in unsorted array | **O(n)** worst-case | May have to inspect all elements |
| Binary search in sorted array | **O(log n)** | Each step eliminates roughly half |
| Append to dynamic array with spare capacity | **O(1)** at storage level | Write into the trailing slot |
| Append to dynamic array needing reallocation | **O(n)** for that call | Move/copy storage buffer |
| Append to dynamic array with geometric growth | **O(1) amortized** | Expansion cost spread across many appends |
| Insert at front or middle of ordered array | **O(n)** worst-case | Shift subsequent elements right |
| Delete at front or middle preserving order | **O(n)** worst-case | Shift remaining elements left |
| Delete last element of dynamic array | **O(1)** as standard operation | Usually decrements length; shrink policy varies by container |
| Copy `n` elements to a new array | **O(n)** | Must write each element/reference |

This table applies under standard models and assumptions regarding storage, data, and primitive operations. Other structures offer different operations—for example, a **circular buffer** supports front/back operations more efficiently, or an **unordered array** allows deletion by swapping with the last element.

### 8.1. Why Does Middle Insertion Cost O(n)?

~~~text
Before insert: [A][B][C][D]    length = 4
Insert X at position 1

Shift D from 3 -> 4
Shift C from 2 -> 3
Shift B from 1 -> 2
Write X at position 1

After insert:  [A][X][B][C][D]  length = 5
~~~

3 elements must be shifted. In general, inserting at index `i` of an array of length `n` requires shifting `n−i` elements if order is preserved.

In the worst case `i=0`, `n` elements must be shifted, so:

\[
T(n)=\Theta(n).
\]

Insertion **is not just a single assignment**: `a[i]=x` replaces an element, whereas `insert(i,x)` creates an additional position.

### 8.2. Why Does Middle Deletion Also Cost O(n)?

~~~text
[A][B][C][D][E]
      ^
     delete C

[A][B][D][E]
~~~

If order is preserved, D and E must be shifted left by one position. Deleting at `i` requires shifting `n−i−1` elements.

If order does not need to be preserved, the last element can be moved into the deleted position and the last slot removed. This can achieve O(1) at the operation level but **changes the order**, so it is only valid when order is not part of the specification.

### 8.3. Illustrative Python Code

~~~python
a = [10, 20, 30, 40]

a.insert(1, 15)
print(a)           # [10, 15, 20, 30, 40]

del a[2]
print(a)           # [10, 15, 30, 40]

a.append(50)
print(a)           # [10, 15, 30, 40, 50]

last = a.pop()
print(last)        # 50
~~~

`append` is an operation on **Python's dynamic-array `list`**, not an automatic property of fixed arrays in C.

## 9. Unordered Deletion: A Conditional Optimization

Suppose we manage an active set of jobs. Arrival order does not matter; we just need a list to iterate over. To delete the element at index `i`, we can overwrite it with the last element and pop the end:

~~~python
def xoa_khong_giu_thu_tu(a: list[int], i: int) -> int:
    if not (0 <= i < len(a)):
        raise IndexError("Invalid index")
    removed = a[i]
    a[i] = a[-1]
    a.pop()
    return removed


jobs = [10, 20, 30, 40, 50]
print(xoa_khong_giu_thu_tu(jobs, 1))  # 20
print(jobs)                         # [10, 50, 30, 40]
~~~

In the standard `list` model, this operation consists of a constant number of accesses and one `pop` at the end, giving **O(1) amortized** cost ignoring special object-handling costs.

However, it is **invalid** if indices represent stable user positions, if data must retain chronological order, or if another structure stores element indices without updating them upon swap.

**Algorithmic optimization always depends on business constraints.**

## 10. Slice Access: Not Single-Element Access

In Python:

~~~python
a = [2, 4, 6, 8, 10]

print(a[2])      # 6
print(a[1:4])    # [4, 6, 8]
print(a[:3])     # [2, 4, 6]
print(a[::2])    # [2, 6, 10]
print(a[::-1])   # [10, 8, 6, 4, 2]
~~~

With `start:stop`, a slice takes from `start` up to **before** `stop`. The `[lo:hi]` syntax corresponds to the half-open interval `[lo,hi)`.

**Complexity:** in Python `list`, `a[lo:hi]` creates a **new list** containing copied references; if `k` elements are taken, it costs **O(k)** time and O(k) storage for references. It does not merely compute an address and return a "free subarray."

Some libraries provide **views**: a slice can reference the same underlying data region without copying at creation time. When mutating a view or resizing the underlying data, the library's contract must be followed.

### 10.1. Shallow Copy and Shared Objects

~~~python
a = [[1], [2]]
b = a[:]       # new list, but inner elements are shared

b[0].append(9)
print(a)       # [[1, 9], [2]]
print(b)       # [[1, 9], [2]]
~~~

`a` and `b` are two distinct lists, but `a[0]` and `b[0]` reference the **same sublist**. "Copying an array" is not necessarily a **deep copy** of all objects.

## 11. Multidimensional Arrays: Double Indexing and Memory Flattening

Arrays need not be one-dimensional. A table of `R` rows and `C` columns can be represented as:

\[
A[i][j],\quad 0\le i<R,\quad 0\le j<C.
\]

For example, a grade table for three learners across four assignments:

~~~text
           Assgn 0  Assgn 1  Assgn 2  Assgn 3
Learner 0        8        7        9        6
Learner 1        5        8        8        7
Learner 2        9        9       10        8
~~~

`A[1][2]` is 8.

### 11.1. Row-Major Storage

For a **rectangular** 2D array stored contiguously row by row, with each element `w` bytes wide and base address `B`:

\[
\operatorname{addr}(A[i][j])
=B+(i\cdot C+j)\cdot w.
\]

In a 3×4 table, element `A[1][2]` has element offset `1×4+2=6`, corresponding to the 6th 0-based element in the flat region.

### 11.2. Column-Major Storage

Some languages/libraries store column by column:

\[
\operatorname{offset}(A[i][j])=j\cdot R+i.
\]

Do not apply the row-major formula to column-major storage. Numerical array libraries may also provide **strides**, views, non-contiguous regions, or zero-copy transposes.

### 11.3. Python List-of-Lists

~~~python
grades = [
    [8, 7, 9, 6],
    [5, 8, 8, 7],
    [9, 9, 10, 8],
]
print(grades[1][2])  # 8

for row in grades:
    for score in row:
        print(score)
~~~

This is a **list containing sublists**; rows are not required to have the same length or reside contiguously in RAM. Hence the row-major address formula **does not directly describe the physical memory** of a Python list-of-lists.

### 11.4. Row Replication by Reference Bug

~~~python
rows, cols = 3, 4
bad = [[0] * cols] * rows

bad[0][0] = 9
print(bad)
# [[9, 0, 0, 0], [9, 0, 0, 0], [9, 0, 0, 0]]
~~~

Cause: the outer list multiplication repeats **references to the same sublist**, rather than creating independent rows.

Correct approach:

~~~python
rows, cols = 3, 4
good = [[0] * cols for _ in range(rows)]
good[0][0] = 9
print(good)
# [[9, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
~~~

### 11.5. Flat Array for a 2D Table

~~~python
rows, cols = 3, 4
flat = [0] * (rows * cols)

def index(i: int, j: int) -> int:
    if not (0 <= i < rows and 0 <= j < cols):
        raise IndexError("Position out of bounds")
    return i * cols + j

flat[index(1, 2)] = 8
print(flat[index(1, 2)])  # 8
~~~

For specialized numeric data, a flat array or typed array can reduce object overhead and improve locality, depending on data type and runtime.

### 11.6. Traversing in Memory Order

If an array is stored row-major, iterating across columns **within a row** generally utilizes cache better than scanning column by column on a large matrix.

~~~text
Row-major:
  (0,0), (0,1), ..., (0,C-1),
  (1,0), (1,1), ...

Column scan:
  (0,0), (1,0), ..., (R-1,0),
  (0,1), (1,1), ...
~~~

Both have asymptotic time **O(RC)**, but the number of cache misses can differ.

## 12. C Arrays: Layout, Pointers, and Bounds

C helps visualize address-based access, while also showing the hazards of unchecked indices.

~~~c
#include <stdio.h>

int main(void) {
    int a[3] = {4, 8, 12};

    for (size_t i = 0; i < 3; ++i) {
        printf("%d\n", a[i]);
    }

    return 0;
}
~~~

The three `int` elements are stored contiguously in the array object. The syntax `a[i]` has access semantics equivalent to `*(a+i)` when `i` is valid.

### 12.1. One-Past-the-End Is Not a Valid Element

For `int a[3]`:

- `&a[0]`, `&a[1]`, `&a[2]` are element addresses.
- `a+3` is a valid **one-past-the-end** pointer in appropriate contexts.
- `*(a+3)` or `a[3]` is an out-of-bounds access, **undefined behavior**.

`a[-1]` likewise does not mean "get the last element" as in Python.

### 12.2. Element Size and Overflow

In C, `sizeof(int)` is platform-dependent, not guaranteed to be 4 bytes. The address formula uses `sizeof(T)` for elements of type `T`.

For a function receiving `pointer` and `length` from untrusted data, one must check both the buffer length and whether allocation size calculations such as `count*sizeof(T)` risk **integer overflow**. An overflowing calculation can lead to allocating an undersized buffer followed by out-of-bounds access.

## 13. Strings, Bytes, and Character Arrays: One Index Can Mean Different Things

In real-world applications, data is not always fixed-size integers. Distinguish:

- **Byte:** raw unit of data in a buffer.
- **Array element:** the value an API uses as its indexing unit.
- **Unicode code point and grapheme cluster:** different views of text.

A UTF-8 encoded Unicode string can use **varying numbers of bytes per code point**. Therefore, one cannot use `B+i×w` with a fixed `w` to access the `i`-th code point in a raw UTF-8 string.

~~~python
s = "Aé😊"
print(len(s))              # 3 code points
b = s.encode("utf-8")
print(len(b))              # 7 bytes
print(b[0])                # 65, value of the first byte
~~~

`len(s)` in Python counts code points, which **does not necessarily** equal the number of visible characters a user perceives. `len(b)` counts bytes, and `b[i]` gets the byte value at position `i`.

**Common bug:** confusing byte positions in network data with character positions in text. If a protocol sends a length in bytes, one cannot arbitrarily use code point counts as buffer byte lengths.

## 14. When Is an Array Better Suited Than Other Data Structures?

| Need | Array / dynamic array | Alternative |
| --- | --- | --- |
| Read the `i`-th element repeatedly | **O(1)** by position | Linked list usually follows links, O(n) |
| Scan large blocks of data | Typically good locality | Linked list has pointer overhead and different locality |
| Repeated insertions at front | Shifts elements, usually O(n) | Deque or linked list with appropriate front operation |
| Repeated appends at end | O(1) amortized with dynamic array | Linked list appends in O(1) if tail is maintained |
| Search by arbitrary key | O(n) scan if unsorted | Hash table averages O(1) lookup under suitable assumptions |
| Maintain sorted data | Binary search O(log n), middle update O(n) | Balanced search tree can update in O(log n) |
| Repeatedly extract priority element | Without auxiliary structure, finding min is O(n) | Heap peeks min in O(1), updates in O(log n) |
| Long FIFO queue | Python list `pop(0)` is typically O(n) | Deque or circular buffer |
| Store sparse graph | Array of adjacency lists fits well | Adjacency matrix may consume `O(V^2)` memory |

Element ordering, stable positions, insert/delete speed, memory overhead, and query patterns all influence the choice. Do not optimize one operation in isolation while ignoring other critical operations.

### 14.1. Stack on a Dynamic Array

A stack follows **LIFO (Last In, First Out)**: the element added last is removed first.

~~~python
stack = []
stack.append("A")
stack.append("B")
print(stack[-1])    # B
print(stack.pop())  # B
print(stack.pop())  # A
~~~

### 14.2. Queue Should Not Repeatedly Delete from the Front of a Python List

A queue follows **FIFO (First In, First Out)**:

~~~python
queue = [1, 2, 3, 4]
first = queue.pop(0)
~~~

`pop(0)` typically shifts the remaining elements, costing O(n). Use `collections.deque` for front/back operations:

~~~python
from collections import deque

queue = deque([1, 2, 3])
queue.append(4)
print(queue.popleft())  # 1
~~~

A **circular buffer** can also use a fixed array with `head` and `tail` indices wrapping modulo capacity to avoid shifting all elements. The **full/empty** conditions and overwrite behavior must be clearly defined.

## 15. Data Types, Mutability, and Element References

### 15.1. Lists Are Mutable, Tuples Do Not Allow Position Reassignment

~~~python
a = [1, 2, 3]
a[0] = 9             # valid: list is mutable

b = (1, 2, 3)
# b[0] = 9           # TypeError: tuple is immutable
~~~

Both `list` and `tuple` in Python support O(1) indexed access in the standard model, but `tuple` does not allow element reassignment. If a tuple contains a mutable object such as a nested list, the **inner object** can still be mutated.

### 15.2. Element Assignment Does Not Necessarily Copy Objects

~~~python
item = {"name": "An", "score": 8}
a = [item]
b = [item]

a[0]["score"] = 10
print(b[0]["score"])  # 10
~~~

Both arrays hold **references to the same object**. Mutating the object through the first array is observable through the second array.

When a system needs independent data snapshots, design appropriate **shallow/deep copying or immutable data**; simply creating a new list is insufficient to guarantee complete independence.

## 16. Binary Search: Leveraging Random-Access Arrays

Accessing `a[mid]` in O(1) is a key component of **binary search** on a **sorted** array.

### 16.1. The Lower Bound Problem

Given an array `a` of `n` integers sorted in **non-decreasing** order, find the **smallest index `p`** such that `a[p]≥x`. If none exists, return `p=n`.

Example:

~~~text
a     = [1, 3, 3, 3, 7, 9]
index =  0  1  2  3  4  5

lower_bound(a, 3) = 1
lower_bound(a, 4) = 4
lower_bound(a, 10) = 6
~~~

This is the **insertion position** problem to maintain order; the output is not necessarily the index of an element equal to `x`.

### 16.2. Implementation

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


print(lower_bound([1, 3, 3, 3, 7, 9], 3))   # 1
print(lower_bound([1, 3, 3, 3, 7, 9], 4))   # 4
print(lower_bound([1, 3, 3, 3, 7, 9], 10))  # 6
~~~

### 16.3. Invariant for Proving Correctness

At the start of each iteration:

\[
0\le lo\le hi\le n,
\]

\[
\forall i<lo:\ a[i]<x,
\]

\[
\forall i\ge hi,\ i<n:\ a[i]\ge x.
\]

That is, all elements **before `lo`** are known to be less than `x`, and all elements **from `hi` onward** are known to be greater than or equal to `x`.

- **Initialization:** `lo=0, hi=n`; both classified regions are empty.
- **Branch `a[mid]<x`:** since the array is non-decreasing, all elements up through `mid` are less than `x`, so `lo=mid+1` preserves the invariant.
- **Branch `a[mid]≥x`:** since the array is non-decreasing, all elements from `mid` onward are not less than `x`, so `hi=mid` preserves the invariant.
- **Termination:** `lo=hi`; by the invariant, this is the first index where `a[i]≥x`, or `n` if none exists.
- **Progress:** the length `hi−lo` is a non-negative integer that strictly decreases on every iteration.

Because the candidate interval roughly halves on each step, the number of iterations is **O(log n)**, each using O(1) indexed access. Auxiliary memory of this code is only O(1).

### 16.4. If the Array Is Unsorted

Binary search is **invalid** when data is unsorted, because `a[mid]<x` does not imply that all elements to the left are also less than `x`. In that case, one must:

- Perform a linear scan, or
- Sort first in `O(n log n)` and then perform many binary queries, or
- Use another data structure suited to the query pattern.

Answering **one query** versus **millions of queries** can lead to different design decisions due to preprocessing cost.

## 17. Prefix Sum: Turning Many Range-Sum Queries into O(1) Access

Suppose we have an integer sequence `a` and need to answer many queries: "What is the sum of elements from index `l` to `r−1`?"

Scanning from `l` to `r−1` each time could take `O(n)` per query. We can **precompute a prefix sum array**:

\[
pref[0]=0,
\]

\[
pref[i+1]=pref[i]+a[i],\qquad 0\le i<n.
\]

Then:

\[
\sum_{i=l}^{r-1}a[i]=pref[r]-pref[l],
\quad 0\le l\le r\le n.
\]

### 17.1. Concrete Example

~~~text
a index:     0   1   2   3
a value:     2   5  -1   4

pref index:  0   1   2   3   4
pref value:  0   2   7   6  10
~~~

The sum over range `[1,4)` is:

\[
pref[4]-pref[1]=10-2=8.
\]

Direct check: `5+(-1)+4=8`.

~~~python
def tao_prefix_sum(a: list[int]) -> list[int]:
    pref = [0] * (len(a) + 1)
    for i in range(len(a)):
        pref[i + 1] = pref[i] + a[i]
    return pref


def tong_doan(pref: list[int], left: int, right: int) -> int:
    n = len(pref) - 1
    if not (0 <= left <= right <= n):
        raise IndexError("Range outside valid bounds")
    return pref[right] - pref[left]


a = [2, 5, -1, 4]
pref = tao_prefix_sum(a)
print(pref)                     # [0, 2, 7, 6, 10]
print(tong_doan(pref, 1, 4))    # 8
~~~

### 17.2. Complexity and Trade-Offs

- Building `pref`: **O(n)** time, **O(n)** space.
- Each range-sum query after preprocessing: **O(1)** arithmetic operations.
- If `a[i]` is updated, many subsequent `pref` values may change, so rebuilding or updating directly can take **O(n)**.

Prefix sums suit **arrays that rarely change but receive many range-sum queries**. If updates and range-sum queries are both frequent, consider a **Fenwick tree (Binary Indexed Tree)** or **segment tree** to support updates and queries in `O(log n)` under their respective assumptions.

### 17.3. Proof of the Formula

From the definition:

\[
pref[r]=a[0]+\cdots+a[r-1],
\]

\[
pref[l]=a[0]+\cdots+a[l-1].
\]

Taking the difference cancels all elements before `l`, leaving exactly:

\[
a[l]+\cdots+a[r-1].
\]

This formula exemplifies **leveraging array structure to trade preprocessing cost for query speed**.

## 18. Two Pointers and Sliding Window on Arrays

Arrays support efficient access at two positions `left` and `right`. Many algorithms exploit this to avoid recomputing already-processed segments.

### 18.1. Two Pointers on a Sorted Array

Problem: given an integer array **sorted in non-decreasing order**, determine whether two elements at **two distinct indices** sum to `target`.

~~~python
def co_hai_phan_tu_tong(a: list[int], target: int) -> bool:
    left, right = 0, len(a) - 1

    while left < right:
        current = a[left] + a[right]
        if current == target:
            return True
        if current < target:
            left += 1
        else:
            right -= 1

    return False


print(co_hai_phan_tu_tong([1, 2, 4, 7, 11], 9))  # True: 2 + 7
~~~

**Why can we advance one end?**

- If `a[left]+a[right]<target`, since the array is sorted, pairing `a[left]` with any element in between **cannot exceed** its sum with `a[right]`. Thus position `left` can be eliminated.
- If the sum is too large, pairing `a[right]` with any element from `left` onward **cannot be smaller** than its sum with `a[left]`; position `right` can be eliminated.

Each step increments `left` or decrements `right`, so there are at most O(n) steps. Without the sorted assumption, this elimination argument is invalid.

### 18.2. Sliding Window for Non-Negative Sums

Suppose `a` consists of **non-negative integers** and we want the **minimum length of a contiguous subarray with sum at least `K>0`**.

~~~python
def min_len_sum_at_least(a: list[int], k: int) -> int | None:
    if k <= 0 or any(x < 0 for x in a):
        raise ValueError("Requires k > 0 and non-negative elements")

    left = 0
    total = 0
    best = len(a) + 1

    for right, x in enumerate(a):
        total += x

        while total >= k:
            best = min(best, right - left + 1)
            total -= a[left]
            left += 1

    return None if best == len(a) + 1 else best


print(min_len_sum_at_least([2, 3, 1, 2, 4, 3], 7))
# 2: subarray [4, 3]
~~~

Each element enters the window at most once and leaves the window at most once. Total pointer movement is O(n), even though the code has a `while` loop nested inside a `for` loop.

**The non-negative condition is crucial:** removing a non-negative element never increases the window sum. With negative numbers, this shrinking rule can miss the optimal solution; another suitable algorithm is needed.

## 19. Index Safety: Correct Bounds Matter More Than Concise Syntax

An index bug can cause a program to return wrong data, throw an exception, or perform invalid memory access, depending on the language and environment.

### 19.1. Common Mistakes

| Mistake | Example | How to handle |
| --- | --- | --- |
| Off-by-one | Loop `i≤n` and read `a[i]` | Use `0≤i<n` when traversing elements |
| Empty array | Read `a[0]` when `n=0` | Check non-empty first |
| Confusing index with ordinal position | "3rd element" accesses `a[3]` | When 1-based counting is used, index is typically 2 |
| Negative index | Assuming `a[-1]` behaves alike across all languages | Check language contract: Python differs from C |
| Assigning instead of inserting | Using `a[2]=x` when length needs to grow | Use the proper insert API |
| Treating capacity as length | Accessing unpopulated slots | Check against **length/size** |
| Forgetting sorted requirement | Running binary search on arbitrary data | Verify sorted precondition |
| Confusing closed/half-open intervals | Need `[l,r)` but access `r` too | Specify bounds consistently |
| User-supplied index | Using directly without validation | Validate type and range |
| Unchecked allocation size | `count*width` overflows | Validate before multiplying/allocating |
| Mutating array while iterating | Deleting elements shifts remaining indices | Iterate intentionally or build separate output |

### 19.2. When a List Is Empty

~~~python
a = []

# print(a[0])       # IndexError
# print(a[-1])      # IndexError

if a:
    print(a[0])
else:
    print("No elements")
~~~

**Limitation:** checking for emptiness does not guarantee the data will not change between the check and the access if the structure can be concurrently mutated.

### 19.3. Checking `0≤i<n` Before Converting to Byte Offset

In APIs receiving untrusted input, validate indices at the **logical level** before computing addresses or slices. If using bounded-width integers, check for potential overflow in `i×w` or in `start+length`.

A common rule when comparing lengths with non-negative integers is to avoid computing a potentially overflowing sum before checking. For example, instead of checking `start+count≤capacity`, check `start≤capacity` and `count≤capacity−start` after verifying values are non-negative and of matching appropriate types.

This is a matter of **data and memory safety**, not just algorithms.

## 20. Arrays in Concurrent Programs and Data APIs

### 20.1. O(1) Access Does Not Imply Thread Safety

Suppose two threads simultaneously update `counter[0]`:

~~~text
counter[0] = 0

Thread A reads 0
Thread B reads 0
Thread A writes 1
Thread B writes 1

Final result = 1, despite 2 increments.
~~~

Two individual accesses may have O(1) complexity, yet the **read–modify–write** `counter[0] += 1` is not automatically an atomic operation. Synchronization mechanisms, atomic operations, or designs avoiding shared mutable data are needed depending on the language.

In C/C++, a **data race** on a non-atomic object can lead to undefined behavior. In Python, safety depends on the interpreter, operation type, and threading model; do not treat the GIL as a correctness guarantee for compound operations or across all runtimes.

### 20.2. A Container May Change Length During Traversal

If a dynamic array is appended to or deleted from while an algorithm uses precomputed indices, those indices may:

- Point to **different elements** after shifting.
- Become invalid after length shrinks.
- Become invalidated references/iterators after reallocation, depending on the container.

Algorithm design must specify whether the array is **immutable during the task**, single-writer, or protected by locks/snapshots during reads.

### 20.3. A Database Is Not a Physical Indexed Array

A relational database table has no fixed row order merely because it stores many records. To fetch the "i-th" item, a query must specify an explicit **order**, typically via `ORDER BY` with sufficiently distinguishing columns.

Even when ordered, an `OFFSET i` query is not necessarily equivalent to O(1) array access `a[i]`; the query engine may have to scan, sort, or skip preceding records.

When an application fetches records from a DB into an array, **in-memory arrays** and **stored data queries** are two different layers. Never use O(1) array access complexity to predict DB offset query costs.

## 21. Real-World Applications: Arrays as the Foundation of Complex Structures

### 21.1. Network and I/O Buffers

Data received over the network typically enters a **byte buffer**. A protocol may specify that:

- Bytes 0–1 are the length field.
- Byte 2 is the message type.
- Subsequent bytes are the payload.

A parser must check **buffer length before reading each field**. Indexed byte access makes decoding fast, while reading past the buffer or confusing endianness can cause serious bugs.

### 21.2. Digital Images

An RGB image has `H` rows, `W` columns, and three color channels per pixel. With contiguous row-major byte representation and one byte per channel:

\[
offset(y,x,c)=(yW+x)\cdot3+c,
\]

with `0≤y<H`, `0≤x<W`, `0≤c<3`.

This is an extension of the 2D indexing formula. Real image libraries may involve **per-row stride, padding, different channel counts, or multi-byte data types**, so always read the format's contract carefully.

### 21.3. Binary Heaps

A **binary heap** can be stored in an array instead of creating linked nodes. With 0-based indexing:

- Parent of `i>0`: \(\lfloor(i-1)/2\rfloor\).
- Left child of `i`: `2i+1`.
- Right child of `i`: `2i+2`.

When a child index is greater than or equal to the array length, that node lacks the corresponding child.

Thanks to indexed access and this mapping, a heap finds the priority element at the root in O(1), with structural update operations typically O(log n). The connection between **arrays**, **binary trees**, and **complexity** is an important example of representational thinking.

### 21.4. Frequency Tables and Counting Sort

If data consists solely of integers within a small range `[0,K]`, an array of length `K+1` can store the occurrence count of each value:

~~~python
def frequency(values: list[int], k: int) -> list[int]:
    if k < 0:
        raise ValueError("k must be non-negative")

    counts = [0] * (k + 1)
    for value in values:
        if not (0 <= value <= k):
            raise ValueError("Value out of range")
        counts[value] += 1
    return counts


print(frequency([2, 0, 2, 1, 2], 2))  # [1, 1, 3]
~~~

Time `O(n+K)`, space `O(K)`. Although reading/writing `counts[value]` is O(1), this approach only makes sense if the key domain is sufficiently small and dense; for very large sparse keys, a hash map can be more memory-efficient.

### 21.5. Numerical Data and Vectorization

A numerical array storing fixed-type elements in a contiguous region enables:

- SIMD/vectorized operations across multiple elements.
- Sequential access to leverage cache/prefetch.
- More efficient bulk data transfers across processing layers when layout matches.

However, actual gains depend on **data type, alignment, stride, block size, library vectorization, and data transfer overhead**. Merely replacing a Python `list` with a numeric library does not guarantee every operation becomes faster, especially for very small datasets or mismatched operations.

## 22. Practice Exercises with Solutions

### Exercise 1. Index and Value

**Problem:** Given `a=[5,8,13,21,34]`. What is the value of `a[3]`? What is the index of the third element?

**Solution:** `a[3]=21`. The third element in 1-based counting has index **2**, value 13.

### Exercise 2. Out of Bounds

**Problem:** An array has `n=7` elements, 0-indexed. Is index `7` valid?

**Solution:** No. The valid range is `0≤i<7`, i.e., 0 through 6.

### Exercise 3. Memory Address

**Problem:** A contiguous array has base address `B=2000` and each element takes 8 bytes. What is the address of `a[5]`?

**Solution:**

\[
2000+5\cdot8=2040.
\]

This is an address in a hypothetical model, not a fixed address predictable in a real program.

### Exercise 4. Read vs. Search

**Problem:** Why is reading `a[100]` O(1) while searching for value 100 in an unsorted array is O(n) worst-case?

**Solution:** Index-based access already knows the **position** and computes the address directly. Searching for a value must locate the element; without ordering information or an auxiliary index, it may have to inspect all elements.

### Exercise 5. Loop Bug

**Problem:** What is wrong with the following code?

~~~python
a = [1, 2, 3]
for i in range(len(a) + 1):
    print(a[i])
~~~

**Solution:** `range(len(a)+1)` also generates index 3, which is out of bounds for an array with `n=3`. Replace with `range(len(a))`, generating 0, 1, 2.

### Exercise 6. Insertion Cost

**Problem:** Given an array of length `n=12`, insert an element at index 3 while preserving order. How many old elements must be shifted?

**Solution:** `n−i=12−3=9` old elements, at indices 3 through 11. In general, worst-case O(n).

### Exercise 7. Unordered Deletion

**Problem:** Array `[A,B,C,D,E]`. Delete B by moving the last element into the deleted slot. What remains in the array?

**Solution:** `[A,E,C,D]`. The operation is fast but does not preserve the original order.

### Exercise 8. Python Slicing

**Problem:** Given `a=[10,20,30,40,50]`. What is `a[1:4]`? Why is that operation not considered O(1) like `a[1]`?

**Solution:** Result `[20,30,40]`. Python `list` creates a new list containing three references; in general, a slice taking `k` elements costs O(k) to copy the references.

### Exercise 9. 2D Array

**Problem:** A row-major array has `R=5` rows and `C=7` columns. What is the 0-based flat index of element `A[2][3]`?

**Solution:**

\[
2\cdot7+3=17.
\]

If each element is 4 bytes, the byte offset from the start is `17×4=68` bytes.

### Exercise 10. Sublist References

**Problem:** Why does `[[0]*3]*2` cause a bug when updating one row? Write the correct way to construct it.

**Solution:** Both rows point to the **same sublist**. Create independent rows:

~~~python
a = [[0] * 3 for _ in range(2)]
~~~

### Exercise 11. Append Cost

**Problem:** Why can a single `append` on a dynamic array be O(n), while many appends are O(1) amortized each?

**Solution:** When capacity is full, a larger buffer must be allocated and `n` elements copied. However, if capacity grows geometrically, the total number of elements copied across `n` appends is bounded by O(n). The amortized average cost per operation is O(1).

### Exercise 12. Lower Bound

**Problem:** Given `a=[1,2,2,2,5,8]`. Compute `lower_bound(a,2)` and `lower_bound(a,3)`.

**Solution:** The results are **1** and **4**, respectively. Index 1 is the first position with value ≥2; index 4 is the first position with value ≥3.

### Exercise 13. Prefix Sum

**Problem:** Given `a=[3,−2,5,1]` and `pref[0]=0`, construct array `pref` and compute the sum over `[1,4)`.

**Solution:** `pref=[0,3,1,6,7]`. The sum over `[1,4)` equals `pref[4]−pref[1]=7−3=4`, matching `−2+5+1=4`.

### Exercise 14. Cost of Nested Loops

**Problem:** Two nested loops both iterate `0..n−1`, each reading `a[i]` and `a[j]`. How many pairs are examined in total?

**Solution:** `n×n=n^2` pairs, so total time is **O(n²)** if processing each pair takes constant cost. A single O(1) access does not make an entire algorithm O(1).

### Exercise 15. Stack or Queue?

**Problem:** You need a FIFO network request queue, frequently appending at the back and removing from the front. Should you use a Python list and repeatedly call `pop(0)`?

**Solution:** No, when the queue is large, front deletion must shift many references, typically O(n). Use `collections.deque` or an appropriate circular buffer for efficient front/back operations.

### Exercise 16. Empty Array Problem

**Problem:** What should a function finding the maximum value of an empty array return?

**Solution:** There is no universal answer. The contract might require **raising an exception**, returning `None`, or using a "no value" result type. Never blindly access `a[0]` when the array is empty.

### Exercise 17. Complexity and Data Types

**Problem:** A Python list stores 1 million integers. Why does saying the **references** lie contiguously not mean 1 million integer objects lie contiguously?

**Solution:** A Python list typically stores a region of **object references**. Each reference may point to an object allocated elsewhere. The cost and locality of operating on those objects depend on actual layout, not just list layout.

### Exercise 18. Preprocessing Trade-Off

**Problem:** An array rarely changes but must answer millions of range-sum queries `[l,r)`. Is scanning each segment or using a prefix sum better?

**Solution:** Use a prefix sum: build in `O(n)` and answer each query in `O(1)`. If the array is updated frequently, revisit the strategy and consider a Fenwick/segment tree.

## 23. Checklist for Using Arrays in Programs

Before applying an index-based operation, check:

1. **What kind of array is it?** Fixed C array, dynamic Python list, typed array, view, or list-of-lists?
2. **Do elements have fixed type/size?** Are you accessing values directly or through references?
3. **Where does indexing start?** 0, 1, or another bound?
4. **Is the valid range clear?** For `n` elements, normally `0≤i<n`.
5. **Can the array be empty?** If so, how do front/back accesses behave?
6. **Are negative indices supported?** What are the language's rules?
7. **Do you only need read/write or insert/delete?** Do not confuse `a[i]=x` with `insert`.
8. **Does order need to be preserved?** If not, unordered deletion may be used.
9. **Is copying required?** Does slicing create a copy or a view? Shallow or deep copy?
10. **How does length differ from capacity?** Spare slots do not imply existing elements.
11. **Is data immutable while the algorithm runs?** Could another thread modify or resize it?
12. **Does the algorithm require sorted data?** Has that condition been guaranteed?
13. **Are there many repeated queries?** Is a prefix sum, index, or preprocessing worth the cost?
14. **Do memory and cache matter?** What are the contiguous layout, stride, and object sizes?
15. **Do indices/lengths come from untrusted input?** Check both bounds and integer overflow.
16. **Have edge cases been tested?** `n=0`, `n=1`, index 0, `n−1`, `n`, duplicate values, very large inputs.
17. **Are you measuring one operation or the whole algorithm?** An O(1) read does not turn an O(n²) loop into O(1).

## 24. Summary: The Power of Arrays Comes from Representation

An array provides a **stable mapping from index to element position**. With appropriately laid-out data, the address of the `i`-th element is computed directly from the base address and element size, enabling **O(1) random access** in the standard model.

However, that property comes with trade-offs:

- **Middle insertion/deletion** typically costs O(n) when order must be preserved.
- **Dynamic arrays** support growth at O(1) amortized cost for appends under suitable capacity growth strategies, though occasional expensive reallocations still occur.
- **Multidimensional arrays** require understanding layout, strides, and the difference between flat arrays and lists of lists.
- **Element type and language** govern mutability, negative index semantics, out-of-bounds error behavior, and whether data resides inline or via references.
- **Memory locality** makes arrays effective in many numerical and data-processing tasks, though it does not replace real CPU/cache/I/O analysis.

From a simple array of learner scores, learners can build **binary search**, **prefix sums**, **two pointers**, **heaps**, **stacks**, **network buffers**, and many more complex data structures. Understanding **indices, length, addresses, operation costs, and invariants** is the foundation for writing correct, safe, and efficient programs.
