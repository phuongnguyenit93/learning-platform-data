# Slices, Views, and Their Relationship to the Original Array

When processing a segment of an array, we often write a **slice** operation: selecting elements from one position to another. Yet a slicing expression may produce either a **new array holding copied elements** or a **view sharing the original array's storage**. Both results can return identical values when read, while behaving very differently on writes, memory usage, and data lifetime.

This lesson belongs to the **Arrays** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, focusing on data representation, invariants, operations, and time/space complexity. Understanding copies vs. views helps prevent unintended mutation bugs, process data segments efficiently, and understand how arrays relate to structures such as stacks, queues, or buffers used in algorithms.

## 1. Three Foundational Concepts

- **Original/source array**: the object or storage region holding the initial elements.
- **Slice**: an ordered subset of elements selected by a position range, sometimes with a **step**. The word "slice" can refer either to the **selection operation** or the **result**, so by itself it does not tell you whether data is copied.
- **View**: an object describing a region or access pattern over existing data, usually sharing **backing storage** with the original array instead of allocating a full copy of the elements.

Picture an array of five elements:

~~~text
Original array A:
index         0      1      2      3      4
           ┌──────┬──────┬──────┬──────┬──────┐
A          │  10  │  20  │  30  │  40  │  50  │
           └──────┴──────┴──────┴──────┴──────┘

Select segment A[1:4] = [20, 30, 40]

Result as a copy:               Result as a view:
┌──────┬──────┬──────┐          ┌────────────────────┐
│  20  │  30  │  40  │          │ base=A, offset=1   │
└──────┴──────┴──────┘          │ length=3, stride=1 │
   separate memory              └─────────┬──────────┘
                                          │
                                A[1], A[2], A[3]
~~~

**Core point:** "having the same values" does not mean "being the same object", nor does it mean "sharing the same memory". To know what happens when one side is modified, check the **exact semantics of the API and data type**.

## 2. Determining Which Elements Belong to a Slice

A common convention in Python, JavaScript, and many other APIs is the **half-open** interval: starting at **start**, ending **before stop**.

~~~text
Index         0    1    2    3    4    5
Value        [A,   B,   C,   D,   E,   F]
                  └──────────┘
                [1:4] = [B, C, D]
~~~

With positive **step = 1**, the segment **[start:stop]** consists of positions:

\[
start,\ start+1,\ \ldots,\ stop-1
\]

when indices are valid and **start < stop**. The number of elements is **stop - start** in that case. With **step > 1**, only certain positions are selected:

~~~python
a = [10, 20, 30, 40, 50, 60]

assert a[1:4] == [20, 30, 40]
assert a[0:6:2] == [10, 30, 50]
assert a[:3] == [10, 20, 30]
assert a[3:] == [40, 50, 60]
assert a[2:2] == []
assert a[::-1] == [60, 50, 40, 30, 20, 10]
~~~

These examples illustrate **Python slice syntax**. Python supports negative indices and negative steps, and normalizes out-of-bounds endpoints according to slice rules; **step = 0** raises an error. APIs in other languages may not support steps, may handle out-of-bounds endpoints differently, or may use closed intervals. Never transfer indexing assumptions blindly from one API to another.

With a step other than 1, element count is no longer simply **stop - start**. For example, **a[0:6:2]** has three elements at indices 0, 2, 4; **a[::-1]** reverses reading order. Distinguish the **logical position inside the slice** from the **actual position in the original array**.

## 3. Mechanism One: Creating a Copy

When a slice operation returns **a new container**, the new container holds the selected items. Modifying an **element slot** of the copy normally does not alter the corresponding slot in the original array.

Example with a **Python list**:

~~~python
original = [10, 20, 30, 40, 50]
segment = original[1:4]    # Python list slicing creates a new list.

assert segment == [20, 30, 40]
assert segment is not original

segment[0] = 999
assert segment == [999, 30, 40]
assert original == [10, 20, 30, 40, 50]

original[2] = -1
assert original == [10, 20, -1, 40, 50]
assert segment == [999, 30, 40]
~~~

For **k** selected elements, creating a copy by copying **k** elements/references typically takes **O(k) time** and **O(k) space for the new container**. Once created, accessing an element of the copy by index remains typically O(1).

**Do not infer that a copy is a deep copy**. Given a list of mutable objects, Python list slicing creates a **shallow copy**: a new list is created, yet its elements are **references to the same inner objects**.

~~~python
rows = [
    {"id": 1, "tags": ["new"]},
    {"id": 2, "tags": ["sale"]},
]
selected = rows[:1]

assert selected is not rows
assert selected[0] is rows[0]  # Inner dict object is shared.

selected[0]["tags"].append("hot")
assert rows[0]["tags"] == ["new", "hot"]

selected[0] = {"id": 99, "tags": []}
assert rows[0]["id"] == 1     # Changing a slot of the new list leaves the original slot unchanged.
~~~

These are two distinct levels of sharing:

1. **Sharing container backing storage**: two names access the same storage slots/positions.
2. **Sharing referenced objects**: two separate containers can still point to the same inner object.

To obtain a **completely independent data snapshot** when mutable objects are nested inside, consider a deep copy or immutable data design. A *shallow copy* only separates the outer container's slots.

## 4. Mechanism Two: A View Sharing Backing Memory

A view typically stores just a small piece of descriptive metadata, such as:

| Component | Meaning |
| --- | --- |
| **base / buffer** | Where the actual data is stored. |
| **offset** | Position of the view's first element in the backing memory. |
| **length / shape** | Number of elements or dimension sizes represented by the view. |
| **stride / step** | Spacing between two consecutive elements in the view's logical order. |
| **dtype / itemsize** | Type and byte size of one element when the system uses binary buffers. |
| **read-only flag** | Whether the view is allowed to write into the underlying data region. |

In a 1D array model with stride measured in **elements**, logical position **i** of the view corresponds to:

\[
\text{index}_{\text{base}}(i)=offset+i\cdot stride,\quad 0\le i<length.
\]

In APIs using **byte stride**, the address is computed by:

\[
\text{address}(i)=\text{baseAddress}+\text{byteOffset}+i\cdot\text{byteStride}.
\]

Both formulas are general models: pay attention to whether stride is measured in **elements or bytes**. For multidimensional arrays, the general formula becomes the sum of index-times-stride terms across each dimension.

~~~text
base:        [10][20][30][40][50][60]
index:        0   1   2   3   4   5

view: offset=1, length=3, stride=2
logical i:    0       1       2
              │       │       │
              ▼       ▼       ▼
base index:   1       3       5
value:       20      40      60
~~~

Because no elements need to be copied, creating a view of an array segment is typically **O(1) time** and **O(1) metadata space** in a fixed-dimension model. Reading one element by view index is typically O(1) via address calculation. Even so, **traversing all k elements still takes O(k)**; large strides can reduce cache efficiency compared to a contiguous segment.

### Buffer View Example Using Python `memoryview`

**memoryview** can create a view over objects supporting the buffer protocol, such as **bytearray**:

~~~python
buffer = bytearray([10, 20, 30, 40, 50])
view = memoryview(buffer)[1:4]

assert list(view) == [20, 30, 40]
view[0] = 99
assert list(buffer) == [10, 99, 30, 40, 50]

buffer[2] = 77
assert list(view) == [99, 77, 40]

independent = bytes(view)  # Create an immutable copy of current contents.
buffer[1] = 11
assert independent == bytes([99, 77, 40])
assert list(view) == [11, 77, 40]
~~~

The example demonstrates both directions:

- **Writing through the view** mutates the corresponding element in the original buffer if both buffer and view allow writes.
- **Writing through the buffer** is also visible through the view while they reference that same data region.

A buffer view **cannot necessarily change length**. In Python, **memoryview** does not support append/delete operations that resize the view. While a `memoryview` still exports the buffer of a **bytearray**, operations that would resize the `bytearray` can raise **BufferError**. These details are Python-specific rules, not universal properties of every view API.

## 5. Differences Between Copies and Views When Mutating Data

Suppose initially **A = [5, 10, 15, 20]** and we select indices 1 up to (not including) 3.

| Scenario | Copy of A[1:3] | View of A[1:3] |
| --- | --- | --- |
| Read immediately after creation | [10, 15] | [10, 15] |
| Write 99 to the first element of the result | A typically stays [5, 10, 15, 20] | If writable, A becomes [5, 99, 15, 20] |
| After A[2] becomes 77 | Copy keeps the old value in its slot | View sees 77 at its second element |
| Extra space to create length-k result | O(k) for the new container | Typically O(1) metadata |
| Data ownership | New container owns its own slots | Depends on source memory/object |
| Creation time | Typically O(k) | Typically O(1) |
| Time to traverse k elements | O(k) | O(k), possibly different cache efficiency |

These rows describe **the same slot level**. For a shallow copy holding references to inner objects, mutating **inside** an inner object can still be observed from both sides.

**Views are not automatically writable:** there exist read-only views, views over immutable data, and views with specific write-permission checks. Meanwhile, some APIs use **copy-on-write**: initially sharing data but creating a copy when written. Therefore, "view" in a specific library's documentation must be checked for writability, copy timing, and behavior when the source mutates.

## 6. Same Name "Slice", Semantics Depend on Type and Library

Do not memorize "slice always copies" or "slice is always a view". Several common APIs:

| Language / API | Example Expression | Result |
| --- | --- | --- |
| Python **list** | **a[1:4]** | New list, **shallow copy** of selected elements. |
| Python **tuple** | **t[1:4]** | Tuple representing selected segment; immutable at tuple level, do not infer view-based writes. |
| Python **bytearray** | **b[1:4]** | New bytearray with copied bytes. |
| Python **memoryview** | **memoryview(b)[1:4]** | View over buffer sharing data, depending on source writability. |
| **NumPy ndarray** | **a[1:4]** (basic slicing) | Usually returns a view sharing data; **advanced indexing** usually creates a copy. |
| JavaScript **Array** | **a.slice(1, 4)** | New Array containing shallow-copied values/references. |
| JavaScript **TypedArray** | **a.subarray(1, 4)** | New view over the same **ArrayBuffer**. |
| JavaScript **TypedArray** | **a.slice(1, 4)** | New TypedArray containing copied data. |
| Java **Arrays.copyOfRange** | **Arrays.copyOfRange(a, 1, 4)** | New array containing copied segment. |
| C++ **std::span** | **std::span(a).subspan(1, 3)** | Non-owning borrowing view over storage. |
| Rust **slice** | **&a[1..4]** | Slice reference, borrowing storage controlled by the borrow/lifetime system. |

**Note:** the two kinds of "copy" in the table can differ at the element level. Integer arrays usually copy values; object arrays may copy **references**. APIs also differ in how they handle out-of-bounds **start/stop** values.

### JavaScript: `Array.slice` vs. `TypedArray.subarray`

~~~javascript
const list = [10, 20, 30, 40];
const copied = list.slice(1, 3);
copied[0] = 999;
console.assert(list[1] === 20); // Array.slice: shallow copy.

const original = new Uint8Array([10, 20, 30, 40]);
const viewed = original.subarray(1, 3);
const detachedCopy = original.slice(1, 3);

viewed[0] = 77;
console.assert(original[1] === 77);
console.assert(detachedCopy[0] === 20);

original[2] = 88;
console.assert(viewed[1] === 88);
console.assert(detachedCopy[1] === 30);
~~~

Here **subarray** and **slice** describe the same index interval, yet one shares the **ArrayBuffer** while the other allocates its own buffer. When working with buffers that can **detach/resize**, check the specific view type's contract because source buffer state can affect view validity or length.

### NumPy: Basic Slicing, Advanced Indexing, and Strides

In NumPy, syntax looks very much like Python lists, yet memory sharing behaves differently:

~~~python
# NumPy must be installed to run this example.
import numpy as np

a = np.array([10, 20, 30, 40, 50, 60])
view = a[1:6:2]       # Basic slicing: view of a[1], a[3], a[5].
copy = a[[1, 3, 5]]   # Advanced indexing: creates a copy.

assert np.shares_memory(a, view)
assert not np.shares_memory(a, copy)

view[1] = 999
assert a[3] == 999
assert copy[1] == 40

isolated = a[1:4].copy()
assert not np.shares_memory(a, isolated)
~~~

A NumPy view can be **non-contiguous in memory**, such as when using step 2, reversing, or extracting a column from a row-major matrix. Element access still works via strides; however, algorithms needing a contiguous region sometimes must make a copy. To verify sharing in practice, use **np.shares_memory** or equivalent checks; the **.base** attribute does not necessarily point directly to the original variable because chains of views can exist.

## 7. Slice Assignment Differs from Slice Expressions

In Python, it is important to distinguish **taking a slice and mutating the copy** from **assigning directly to a slice on the left-hand side**.

~~~python
a = [10, 20, 30, 40]

part = a[1:3]        # Creates a new list: [20, 30].
part[0] = 99
assert a == [10, 20, 30, 40]

a[1:3] = [70, 80]    # Replaces the segment directly inside a.
assert a == [10, 70, 80, 40]

a[1:3] = [5]         # Slice assignment can change list length.
assert a == [10, 5, 40]
~~~

The expression **a[1:3]** on the right-hand side of an assignment creates a **new list**; the syntax **a[1:3] = ...** on the left-hand side requests **mutating `a` itself**. You cannot take "list slicing makes a copy" and infer that left-hand slice assignment leaves the original list untouched.

With non-unit steps, Python requires the number of assigned elements to **equal** the number of selected positions:

~~~python
a = [0, 1, 2, 3, 4, 5]
a[::2] = [10, 20, 30]
assert a == [10, 1, 20, 3, 30, 5]

# a[::2] = [100, 200] -> ValueError: element count mismatch.
~~~

Slice assignment can shift trailing elements and resize the list, so one must typically consider **O(n + k)** cost in list length and inserted/replaced count; exact cost depends on the case and implementation. For a fixed-length view like **memoryview**, this syntax cannot be used to arbitrarily lengthen or shrink the buffer.

## 8. Multidimensional Slices and Memory Contiguity

A 2D array can be represented in **row-contiguous** or **column-contiguous** memory. With **row-major** storage, the next element in the **same row** is typically closer in memory than the next element in the **same column**.

~~~text
3 × 4 Matrix:
             c0  c1  c2  c3
        r0  [ 1,  2,  3,  4 ]
        r1  [ 5,  6,  7,  8 ]
        r2  [ 9, 10, 11, 12 ]

Flat row-major storage:
[1][2][3][4][5][6][7][8][9][10][11][12]

Column c1: [2, 6, 10]
  Values are spaced 4 elements apart in storage.
~~~

A column view can store an **offset** to its first element and **stride = row length**. No copy is needed merely to represent the column, yet traversing a column can touch more cache lines than traversing a contiguous row.

NumPy example:

~~~python
import numpy as np

matrix = np.arange(12).reshape(3, 4)
column = matrix[:, 1]          # View containing [1, 5, 9].

assert column.tolist() == [1, 5, 9]
assert np.shares_memory(matrix, column)

column[0] = -1
assert matrix[0, 1] == -1

continuous = column.copy()    # Copy for separate processing.
continuous[0] = 777
assert matrix[0, 1] == -1
~~~

In an `ndarray`, a 2D element address is typically computed by:

\[
\text{address}(i,j)=\text{baseAddress}+\text{offset}+i\cdot s_0+j\cdot s_1,
\]

where **s₀**, **s₁** are **byte** strides. A **transpose** can usually create a view by swapping shape and strides, though not every shape transformation guarantees zero-copy. **Reshape** may return a view or a copy depending on data layout and API conditions.

When choosing between a view and a copy, weigh two costs: **immediate copy cost at creation** vs. **repeated access cost afterward**. Copying once to a contiguous region can pay off if an algorithm repeatedly traverses a non-contiguous slice; for a single short pass, a view typically saves work.

## 9. Original Array Lifetime, Aliasing, and View Validity

**Aliasing** occurs when multiple names or objects access the same memory region. This is a strength of views, yet also a source of bugs:

~~~text
               ┌──────────────┐
 view_1 ──────►│              │
               │ ORIG BUFFER  │
 view_2 ──────►│              │
               └──────────────┘

Mutating via view_1 can cause view_2 to observe new data.
~~~

When using views, answer clearly:

- **Who owns the memory?** Does the view merely borrow memory, or hold a strong reference preventing reclamation of the source?
- **Can the original array resize?** Could appending elements trigger reallocation and leave the view pointing to stale storage?
- **Can the view mutate data?** If so, which other components will observe the changes?
- **Do multiple threads read/write concurrently?** Views do not automatically provide synchronization or prevent *data races*.
- **Does the result need long-term retention?** If the source will be reused or freed, a copy may be the safer choice.

### Lifetime Examples in C++ and Rust

**std::span** in C++ is a non-owning view. The example below is valid as long as the vector does not reallocate while the span is in use:

~~~cpp
#include <span>
#include <vector>

std::vector<int> values{10, 20, 30, 40};
std::span<int> view(values.data() + 1, 2);

view[0] = 99;          // values[1] becomes 99.
// Do not call operations that could reallocate the vector
// while still accessing the old view.
~~~

If **std::vector** **reallocates** after an operation like **push_back**, pointers/spans to the old storage become invalidated; continuing to access through them is undefined behavior. If the vector only gets new values assigned while storage and positions remain valid, the span still sees the new values. **std::span** does not manage memory lifetimes for the user.

In Rust, a **slice** such as **&a[1..3]** borrows data, and the compiler enforces borrow and lifetime rules in safe Rust; operations resizing the container are rejected while an incompatible borrow is active. This prevents a class of dangling-pointer bugs at compile time, though ownership rules and `unsafe`/FFI cases still require care.

Python's **memoryview** typically retains the buffer source via the buffer protocol, while the buffer-providing object may restrict resizing. These different mechanisms all address **whether a view remains valid when the source data changes**.

### Small Views Can Keep Large Buffers Alive

Suppose a large buffer holds millions of bytes, yet the system only needs to keep a 16-byte segment. Storing a view referencing that buffer can **keep the entire source memory region alive** even though only 16 bytes are used. Copying 16 bytes into a small separate buffer sometimes **saves long-term memory** over keeping a view.

This tradeoff is invisible if you only look at a view's O(1) auxiliary space: **small metadata** does not imply **small retained memory**.

## 10. Overlapping Slices and Update Operations

Two views can point to **overlapping** segments of the same original array:

~~~text
A       [ 0 ][ 1 ][ 2 ][ 3 ][ 4 ][ 5 ]
view X       [ 1 ][ 2 ][ 3 ]
view Y             [ 2 ][ 3 ][ 4 ]
                         ↑
                X and Y both view positions 2, 3
~~~

Writing to the intersection through view X changes what view Y reads. Subtle bugs appear when an algorithm **reads from a source region and writes to an overlapping destination** while assuming source data stays intact.

For example, intending to "shift a segment right by one position":

~~~text
Initial:  [1, 2, 3, 4, 5]
Goal:     [1, 1, 2, 3, 5]

If iterating left-to-right and overwriting directly:
  A[2] = A[1]
  A[3] = A[2]   <- A[2] was already overwritten!
  result can be wrong.

Must choose the right write direction (right-to-left),
or use a temporary buffer / API with explicit overlap-handling semantics.
~~~

This ties directly to **copying semantics**: C APIs like **memmove** have overlap-handling semantics for overlapping source and destination; **memcpy** requires non-overlapping regions per its contract. Similarly, NumPy or other libraries may create temporaries for certain assignment expressions, yet you should never assume every view operation automatically protects against overlap effects.

In Python lists, **a[1:4] = a[0:3]** evaluates the right-hand side into a new list before replacing the slice, thus taking a temporary snapshot of the three slots at the container level:

~~~python
a = [1, 2, 3, 4, 5]
a[1:4] = a[0:3]
assert a == [1, 1, 2, 3, 5]
~~~

When porting an algorithm to shared-memory views, re-verify update ordering and overlap contracts.

## 11. Complexity Evaluation: Creation Cost vs. Usage Cost

Suppose the original array has **n** elements, the selected segment has **k** elements, and views have a fixed number of dimensions.

| Operation | Creating Copy of k-Element Segment | Creating View of k-Element Segment |
| --- | --- | --- |
| **Result initialization** | O(k) time | Typically O(1) time |
| **Extra space at creation** | O(k) for copied elements/references | Typically O(1) metadata |
| **Read one element at valid index** | O(1) | Typically O(1) when represented with offset/stride |
| **Write one element** | O(1) into copy, if writable | Typically O(1) into shared region, if writable |
| **Traverse all k elements** | O(k) | O(k) |
| **Detach data completely from source** | Container is detached at slot level, though inner objects may still be shared | Must create an actual copy to separate storage |
| **Access with large stride** | Can be contiguous after copying | May have poorer cache locality even with same Big-O |

**Important assumption:** the table describes standard slice/view APIs. Not every arbitrary view has O(1) access: a view defined via an arbitrary filter or transformation can have different costs. Copying complex objects can also cost more than a fixed assignment. When analyzing, state the data type and cost model explicitly.

### Decision Example by Usage Count

Suppose you need a column of **k = 100,000** numbers from a matrix and process it:

- **Single pass**: a view avoids an O(k) copy; suitable if access is fast enough.
- **One thousand passes**: if column elements are spaced far apart in bytes, a contiguous copy can improve cache locality across a thousand passes enough to outweigh the initial copy cost.
- **Need to mutate the original matrix column**: a writable view matches intent; a copy would require writing results back.
- **Need to retain results after freeing/reusing source buffer**: an independent copy simplifies lifetime management.

You cannot determine which is faster from Big-O alone: both a thousand passes are O(1000k), whereas constant factors depend on stride, cache, data type size, and library optimizations. **Benchmarking on real workloads** is the follow-up step after analysis.

## 12. Practical Applications in Algorithms and Data Structures

### 12.1. Divide and Conquer on Arrays

In a segment-processing algorithm, you may recurse on the left and right halves. If each recursion level **copies** a slice, total time and allocations can be much higher than simply **passing an index pair (lo, hi)**.

Example divide-and-conquer sum using half-open intervals:

~~~python
def sum_range(a, lo, hi):
    """Compute sum of a[lo:hi] without creating sublists."""
    if hi <= lo:
        return 0
    if hi - lo == 1:
        return a[lo]
    mid = lo + (hi - lo) // 2
    return sum_range(a, lo, mid) + sum_range(a, mid, hi)


data = [1, 2, 3, 4, 5, 6]
assert sum_range(data, 0, len(data)) == 21
assert sum_range(data, 1, 4) == 9
~~~

Each recursive call passes **two indices**, avoiding allocating arrays for subsegments. This example is not meant to sum faster than Python's **sum(a)**; it illustrates representing **segments by boundaries**, useful in divide-and-conquer, binary search, and buffer operations.

### 12.2. Sliding Window

If you compute the sum of every length-**k** window of an array of length **n** by repeatedly slicing **a[i:i+k]**, each window can incur O(k) copying, leading to O(nk) total work across windows (and total allocated elements across slice creations).

If only the **sum** is needed, maintain a running sum:

~~~python
def window_sums(a, k):
    if not (1 <= k <= len(a)):
        raise ValueError("k must be in [1, len(a)]")

    current = sum(a[:k])
    result = [current]
    for right in range(k, len(a)):
        current += a[right] - a[right - k]
        result.append(current)
    return result

assert window_sums([1, 2, 3, 4, 5], 3) == [6, 9, 12]
~~~

This function still creates an **initial slice a[:k]** of O(k) elements to compute the first sum. You can avoid the initial copy with **sum(a[i] for i in range(k))** or **sum** over a suitable iterator if minimizing allocations. Once the initial sum is ready, each subsequent window updates in O(1); total time is O(n), and output space is O(n - k + 1).

If an algorithm genuinely needs to inspect all **k elements of every window**, a view or index pair avoids repeated copy allocations, though it does not eliminate processing the elements themselves.

### 12.3. Packet Parsing, Images, and Binary Data

A packet-reading system can use **memoryview** to extract headers and payloads inside a buffer; an image decoder can use a view of a pixel region for zero-copy processing. These problems benefit when passing many large data segments through processing stages.

However, if the source buffer will be **reused to receive new packets** after the function returns, holding onto a long-lived view can cause contents to change unexpectedly (when the system permits reuse). When persistent retention is needed, make a copy at the appropriate boundary.

### 12.4. Stacks, Queues, and Circular Arrays

An array-backed stack can represent active elements as **[0, size)**, whereas a circular queue can have data wrapping across **the end and start of the buffer**. In a circular queue, a contiguous logical segment is not necessarily one physically contiguous slice in memory:

~~~text
Physical buffer: [C][D][ ][ ][A][B]
Index:            0  1  2  3  4  5

Logical queue: A, B, C, D
               └── head at 4, then wraps around to 0
~~~

A single contiguous view may not represent all valid queue elements when wrapping around the end. You can handle it as **two segments** or expose an iterator interface hiding logical fragmentation. Queue invariants (head, size, capacity) dictate how logical positions map to physical indices.

## 13. Misconceptions to Avoid

| Misleading Statement | Correct Understanding |
| --- | --- |
| "Array slicing always creates a copy." | Depends on type and API: Python list slicing creates a new list, NumPy basic slicing usually creates a view. |
| "Slice and view are the same thing." | Slice is the selection operation/segment; view is a result representation that shares memory. |
| "A copy cannot affect the original array." | A shallow copy can still share inner objects; mutating inner objects is visible from both sides. |
| "Views are always writable." | Views can be read-only or subject to source constraints. |
| "A view is O(1), so all processing on it is O(1)." | Usually only **creating the view** is O(1); traversing k elements still takes O(k). |
| "A small view always uses the least memory." | A small view can keep a large source buffer alive; a small copy can save memory if stored long-term. |
| "Two views do not overlap if they are different objects." | They can still point to the same memory region; check offsets, strides, and backing buffers. |
| "Taking a Python slice and modifying an element modifies the original list." | For lists, **part = a[1:3]** makes a new list. Only **a[1:3] = ...** assigns directly into the original list. |
| "Resizing the original array does not affect views." | In C++ it can invalidate views; Python memoryview can block resizing; depends on API. |
| "A contiguous index range means physically contiguous data." | In multidimensional views, strides or circular queues can make data non-contiguous in memory. |

## 14. Workflow for Choosing Copy vs. View

When given a requirement to "process elements from i to j", decide in order:

1. **Confirm segment semantics:** half-open or closed? Any step, negative indices, or multiple dimensions? Validate **0 ≤ i ≤ j ≤ n** when using unit-step half-open intervals in APIs requiring valid bounds.
2. **Determine what the API returns:** a new container, a borrowing view, or a result sharing inner objects? Read the type contract rather than guessing from the word **slice**.
3. **Determine mutation permissions:** do you want to update the original array or obtain an isolated result? If read-only, a read-only view may fit.
4. **Determine lifetimes:** can the source be reallocated, reused, or freed before processing finishes? Would a view keep a huge source alive?
5. **Estimate costs:** element count **k**, number of passes, stride, contiguity, and retained memory. Compare initial copy cost against subsequent access benefits.
6. **Check edge cases:** empty segment, single-element segment, overlap, indices at boundaries, source mutation, and mutable element objects.

### Decision Example

A program receives a **bytearray** of data, needs to parse a 32-byte header, and stores those 32 bytes in a multi-day history log:

- While parsing immediately on the original buffer, **memoryview(buffer)[:32]** avoids copying.
- When saving to history and the original buffer will be reused, **bytes(view)** creates an immutable copy, avoiding retaining the whole buffer and preventing history corruption.
- If you want to edit the original buffer itself, use a writable view and ensure writes stay within valid bounds.

Different needs at different stages can lead to **using a view first, then copying at the storage boundary**.

## 15. Self-Check Questions

1. Given **a = [10, 20, 30, 40]**, after **b = a[1:3]** and **b[0] = 99**, what is **a[1]** in Python? Why?
2. Given **a = [{"x": 1}]**, after **b = a[:]** and **b[0]["x"] = 2**, what is observed via **a**? What does this say about shallow copies?
3. If a view has **offset = 2**, **length = 3**, **stride = 2**, which indices in the original buffer correspond to its three logical positions?
4. A segment has one million elements and must be passed to a read-only function once. Why might a view make more sense than a copy? What lifetime risks exist?
5. Why can a 16-byte view cause higher application memory usage than copying those 16 bytes?
6. Why must overlapping source/destination regions be checked when shifting elements via views?
7. In Python, why can **a[1:3] = [7]** change a list's length, whereas resizing a `memoryview` in the same way generally cannot?
8. Why does a circular queue sometimes require two physical segments to represent one contiguous logical sequence of elements?
9. When should you consider copying a non-contiguous column of a matrix into a contiguous memory region?

**Takeaway:** a slice tells **which elements are selected**, whereas **copy vs. view** determines **how data is owned and shared**. Copies typically take O(k) to create yet separate storage slots; views are typically O(1) via metadata yet can share mutations and depend on buffer lifetimes and stride layouts. In every algorithm, check **API semantics**, **source array invariants**, **aliasing possibilities**, and **end-to-end operation costs**, rather than judging from slice syntax alone.
