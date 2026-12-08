# Arrays as a Mapping from Indices to Elements

> **Chapter:** Arrays  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

An array is one of the most fundamental data structures: each element is **identified by an index**. When we write `A[i]`, we are asking: "In array `A`, which element does index `i` map to?". This perspective helps explain array behavior before discussing memory allocation or language-specific syntax.

This lesson belongs to the foundations of data structures, where we study arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; while analyzing invariants, operations, and time/space costs to choose a representation suited to the problem.

## 1. Abstract Model: An Array Is a Mapping

Given a valid index set `I` and a set of element values `V`, an array is modeled as a mapping:

\[
A : I \to V
\]

This means **for every valid index `i` in `I`, the array determines exactly one value `A[i]` in `V`**. For a 0-indexed one-dimensional array of length `n`, the index domain is typically:

\[
I_n = \{0,1,2,\ldots,n-1\}.
\]

For example, `A = [12, 7, 12, 30]` has:

| Index `i` | `0` | `1` | `2` | `3` |
|---|---:|---:|---:|---:|
| `A[i]` | `12` | `7` | `12` | `30` |

```text
          A: I → V

 Index          Value
   0  ──────────▶  12
   1  ──────────▶   7
   2  ──────────▶  12
   3  ──────────▶  30
```

Key points:

- **Indices distinguish positions, not values.** Having two indices `0` and `2` both map to `12` is completely valid; elements do not have to be distinct.
- **Every valid index determines an element** at the time under consideration. Index `4` does not belong to the domain `I_4`, so `A[4]` is meaningless under this array's contract.
- **Order is defined by indices.** The sequence `[12, 7, 12, 30]` differs from `[7, 12, 12, 30]` even though both contain the same multiset of values.
- **The index domain can be empty.** An array of length `0` has `I_0 = \varnothing`; no position is allowed to be read.
- **There is no unique inverse mapping in general.** Since the value `12` appears twice, knowing only the value `12` is not enough to determine a unique index.

An array is a *total mapping over its valid index domain*; saying `A[100]` does not exist when `100\notin I` does not mean the mapping lacks a value at an index that is actually permitted.

### 1.1. Index, Length, and Element Are Three Different Concepts

For `A = [12, 7, 12, 30]`:

- **Length** `n = 4`: there are four logical positions.
- **Index** `i = 2`: the third position if counting from 1.
- **Value** `A[2] = 12`: the content currently associated with that index.

Do not equate "the third index" with "value equal to 3", or mistake `n` for the largest index. With 0-based indexing, **the last index is `n-1`**, provided `n>0`.

### 1.2. 0-Based Indexing and Other Conventions

Some systems use 1-based indexing; some languages or libraries allow choosing an arbitrary lower bound. In those cases the model is still a mapping, only with a different domain `I`. For example:

```text
0-based indexing:  I = {0, 1, 2}       A[0], A[1], A[2]
1-based indexing:  I = {1, 2, 3}       A[1], A[2], A[3]
```

In this lesson, formulas and examples primarily use **0-based indexing**. Always check the convention of the API in use rather than assuming all languages behave identically.

## 2. Why Is Indexed Array Access Efficient?

For a **contiguous array of fixed-size elements**, index `i` is converted to an address with a single arithmetic calculation:

\[
\operatorname{address}(A[i]) = \operatorname{base} + i\times w
\]

where `base` is the address of the first element, `w` is the number of bytes of one element slot, and `0\le i<n`.

For example, assuming `base = 1000` and each element occupies `4` bytes:

```text
  Index:          0        1        2        3
  Element:      [12]      [7]      [12]     [30]
  Address:       1000     1004     1008     1012

  A[2] = value at address 1000 + 2 × 4 = 1008
```

Because there is no need to traverse from `A[0]` to `A[i]`, **reading or writing a slot at a known index** takes `O(1)` time in the standard RAM model. This is the **random access** property.

However, we must distinguish **logical representation** from **physical representation**:

- A raw `int` array in C can store integers directly in contiguous cells.
- In CPython, a `list` typically stores **contiguous references** to objects; the objects themselves may live scattered elsewhere. Fetching a reference slot by index is still an `O(1)` operation under this model.
- The abstract model `A:I\to V` does not itself require values to be contiguous. Contiguity is a **representation choice** that implements indexed access at low cost.

The `O(1)` time refers to selecting and reading/writing the **slot**. If an assignment also copies a large object by value, the copy cost depends on the object size and must be accounted for separately. Similarly, real-world cache and memory limits are not fully captured by Big-O alone.

## 3. Contract of the Two Basic Operations: Read and Write

Suppose `A` has length `n`. The two most basic operations are:

```text
get(A, i)      → returns A[i]
set(A, i, x)   → replaces the value at index i with x
```

**Common precondition** with 0-based indexing:

\[
0\le i<n
\]

Postcondition of `get`: returns the value currently associated with index `i`, without changing the logical contents of the array. Postcondition of `set`: the element at `i` becomes `x`, while all other positions remain unchanged.

Writing `A_{old}` for the mapping before the operation and `A_{new}` for the mapping after `set(A,i,x)`, we have:

\[
A_{new}[j] =
\begin{cases}
x, & j=i,\\
A_{old}[j], & j\neq i.
\end{cases}
\qquad \text{for all }j\in I_n.
\]

The condition "every index other than `i` remains unchanged" is the **frame condition**. Simply stating "after writing, `A[i]=x`" is not enough if an implementation could accidentally corrupt other elements.

### 3.1. Example of Updating a Mapping

```text
Before: A = [12, 7, 12, 30]

set(A, 1, 99)

After:  A = [12, 99, 12, 30]
                 ↑
           only A[1] changes
```

The length remains `4`, and the index set remains `\{0,1,2,3\}`. **Replacing a value at a position** is different from **inserting a new element**: replacement does not shift subsequent indices.

### 3.2. Boundaries and Invalid Indices

A safe API usually checks bounds or provides an error-reporting mechanism when `i\notin I`. For example, with `n=4`:

| Index | Valid? | Explanation |
|---:|---|---|
| `0` | Yes | First element. |
| `3` | Yes | Last element. |
| `4` | No | Equals `n`, exceeds the last index `n-1`. |
| `-1` | No under the 0-based contract here | Some languages/libraries have their own negative-index rules. |

In Python, `a[-1]` typically means the **last element**, and `a[-2]` is the second-to-last element. This is an index-translation rule provided by the API and does not alter the standard `0..n-1` index model when we specify an array ourselves. In C/C++, an out-of-bounds access via subscript syntax is not automatically guarded as in Python; safety depends on the language, container type, and specific access method.

### 3.3. Python Code Illustrating a Fixed-Length Array Contract

To make the index domain clear, the example below intentionally uses a simple integer array class. The class keeps a fixed length and rejects negative indices, even though Python's internal `list` supports negative indices.

```python
class IntArray:
    def __init__(self, length: int) -> None:
        if length < 0:
            raise ValueError("length must be non-negative")
        self._data = [0] * length

    def __len__(self) -> int:
        return len(self._data)

    def _check_index(self, index: int) -> None:
        if not isinstance(index, int) or not 0 <= index < len(self._data):
            raise IndexError("array index out of bounds")

    def get(self, index: int) -> int:
        self._check_index(index)
        return self._data[index]

    def set(self, index: int, value: int) -> None:
        self._check_index(index)
        self._data[index] = value


a = IntArray(4)
a.set(0, 12)
a.set(1, 7)
a.set(2, 12)
a.set(3, 30)
assert len(a) == 4
assert [a.get(i) for i in range(len(a))] == [12, 7, 12, 30]

a.set(1, 99)
assert [a.get(i) for i in range(len(a))] == [12, 99, 12, 30]

try:
    a.get(4)
except IndexError:
    pass  # conforms to contract: index 4 is outside [0, 4)
else:
    raise AssertionError("must reject invalid index")
```

This example uses Python to clearly illustrate the contract, not to faithfully replicate raw array memory management. The `_` in `_data` is only a convention indicating an internal field, not a mechanism that completely blocks external modification. For real arrays, an API may use different naming, data types, and error policies.

## 4. Representation Invariants of an Array

A data type is only reliable when its operations always maintain a valid state. For a fixed-length array of length `n`, common invariants are:

```text
n ≥ 0
storage has enough room for n valid slots
each i in [0, n) maps to exactly one slot
get/set outside [0, n) is disallowed
```

If an array holds uninitialized values in a language that permits that, the contract must additionally allow reading **only properly initialized elements**. The physical existence of a slot does not automatically mean it can be validly read.

For a **dynamic array**, further distinguish:

```text
0 ≤ size ≤ capacity
Valid logical indices: 0 ≤ i < size
Physical buffer:       capacity allocated slots
```

For example, with `size=3, capacity=8`: only indices `0,1,2` belong to the active array mapping. Slots `3..7` are reserved capacity, **not** five additional logical elements.

```text
Buffer: [ A | B | C | _ | _ | _ | _ | _ ]
         3 elements     5 reserved slots
         size = 3       capacity = 8
```

If only `A[1]` is replaced, `size` and `capacity` do not change. If `append(D)` succeeds, the mapping is extended from `I_3` to `I_4` and `A[3]=D`. When full, a dynamic array may allocate a new larger buffer and copy/move the slots before completing the operation.

## 5. Why Do Insertion and Deletion Change the Index Mapping?

**Replacement** is assignment at an existing index; **insertion** and **deletion** change the index set and can also alter the logical positions of many elements.

Suppose `A=[10,20,30,40]`. Inserting `15` at index `1` yields:

```text
Indices before: 0    1    2    3
Values:        10   20   30   40

Insert 15 at index 1

Indices after:  0    1    2    3    4
Values:        10   15   20   30   40
                    ↑    └──── old elements shift indices
```

For `0\le k\le n`, inserting `x` at index `k` of an array of length `n` produces an array of length `n+1`:

\[
A' [j] =
\begin{cases}
A[j], & 0\le j<k,\\
x, & j=k,\\
A[j-1], & k<j\le n.
\end{cases}
\]

Because values from `k` onward must be shifted to preserve order when represented in a contiguous region, inserting at the beginning or middle typically takes `O(n)` time in the worst case, even when free capacity remains.

When **deleting at index `k`** (`0\le k<n`), values after `k` must shift left; the new length is `n-1`:

\[
A'[j] =
\begin{cases}
A[j], & 0\le j<k,\\
A[j+1], & k\le j<n-1.
\end{cases}
\]

Deleting at the end does not require shifting other elements and is usually `O(1)` if there is no buffer shrinking or expensive element destruction. **An index is a position identifier at a point in time**, not inherently a persistent identifier of an object when the array permits insertions/deletions.

### 5.1. Appending at the End and Amortized Cost

Appending an element to the end of a dynamic array has two cases:

1. **Capacity remaining:** write to slot `size` and increment `size`; `O(1)` time.
2. **Out of capacity:** allocate a new buffer and copy/move the `n` existing elements before appending; that step can take `O(n)`.

If capacity grows exponentially (for instance, roughly doubling), the total cost of `n` appends starting from an empty array is `O(n)` under the standard model. Therefore each `append` has **amortized** `O(1)` cost, even though an individual call can take `O(n)`. This amortized conclusion depends on the growth policy and does not automatically hold for every expansion strategy.

## 6. Cost Table of Array Operations

The table below assumes the array is stored in order in a contiguous region; `n` is the number of logical elements, and operating on a single slot has constant cost.

| Operation | Time | Auxiliary Space per Operation | Explanation |
|---|---|---|---|
| Read `A[i]` with valid `i` | `O(1)` | `O(1)` | Located directly from index. |
| Write `A[i]=x` with valid `i` | `O(1)` | `O(1)` | Replaces one slot. |
| Length `len(A)` when `size` field exists | `O(1)` | `O(1)` | Returns stored element count. |
| Traverse all `n` elements | `O(n)` | `O(1)` if no copy is made | Must read `n` slots sequentially. |
| Search value in unsorted array | `O(n)` worst case | `O(1)` | May have to inspect all `n` elements. |
| Binary search in sorted array | `O(\log n)` | `O(1)` with iterative implementation | Each step discards roughly half the index range. |
| Insert at an index in dynamic array | `O(n)` worst case | `O(1)` if room exists; possibly `O(n)` on reallocation | Shifts elements or expands buffer. |
| Delete at an index, preserving order | `O(n)` worst case | `O(1)` if no reallocation | Shifts subsequent elements. |
| Append at end of dynamic array | `O(1)` amortized; `O(n)` on resize | `O(1)` if room exists; `O(n)` on resize | Depends on capacity. |
| Delete at end without shrinking buffer | `O(1)` | `O(1)` | Only decrements logical element count. |

An array holding `n` values uses `O(n)` overall space in standard representations, though a **dynamic array** may reserve a capacity larger than its size and thus consume extra unused slots. Having `O(1)` slot-read cost does not make an operation over all elements `O(1)`: complexity depends on the actual amount of work performed.

### 6.1. A Note on Sorted Arrays

If `A` is sorted, **searching for a value** can use `O(\log n)` binary search thanks to direct access to the middle index. However, **inserting** a new value in its proper position still requires shifting elements in `O(n)` worst-case time. Thus, "fast search" and "fast update" are two separate requirements.

## 7. Multidimensional Arrays Are Also Mappings

A two-dimensional array of dimensions `R\times C` is described as a mapping from **index pairs**:

\[
A : I_R\times I_C \to V.
\]

Example `2 × 3` matrix:

```text
          c=0   c=1   c=2
    r=0   [ 5 |  8 |  1 ]
    r=1   [ 9 |  2 |  7 ]
```

`A[1][2]=7` in 2D access notation, and the pair `(1,2)` differs from index `2` of a 1D array.

When data is stored **row-major** in a contiguous flat region, the pair `(r,c)` maps to a linear index:

\[
\operatorname{offset}(r,c) = r\times C+c.
\]

For example, `R=2, C=3`: `(1,2)` has offset `1×3+2=5`, i.e., the sixth element in the flat region `[5,8,1,9,2,7]`. If each element occupies `w` bytes, the address is `base + (r×C+c)×w`.

Some systems use **column-major** order or allow custom `stride`; the layout formula must match the actual choice. In Python, `[[5,8,1], [9,2,7]]` is a list containing references to sublists; this representation does not itself guarantee that all numbers reside in a single contiguous `2×3` block. It can also allow rows of different lengths, in which case the valid column domain depends on the row.

### 7.1. Higher-Dimensional Arrays and Index Bounds

For a three-dimensional array of dimensions `D_1×D_2×D_3`, a box-shaped index domain has the form:

\[
I_{D_1}\times I_{D_2}\times I_{D_3}.
\]

To validate access `A[i][j][k]`, **each coordinate** must be checked: `0≤i<D_1`, `0≤j<D_2`, `0≤k<D_3`. The "mapping from an index tuple to a value" view generalizes naturally from one dimension to many without depending on a language's `[][]` or `[i,j]` syntax.

## 8. Distinguishing Arrays from Hash Tables and Linked Lists

An array is a mapping from indices to elements, but **not every mapping should be implemented with an array**.

| Structure | How Elements Are Identified | Notable Properties |
|---|---|---|
| **Array** | Integer index in a structured domain, e.g., `0..n-1` | `O(1)` indexed slot access when stored contiguously. |
| **Hash table** | Key from a general key set, via hash function and collision handling | Expected `O(1)` lookup under suitable assumptions; does not guarantee linear index order. |
| **Linked list** | Following links from the head node to reach a position | Positional access is typically `O(n)`; relinking at a known node can be `O(1)`. |

For example, if you need to store student scores by ID from `0` to `999` and most IDs are used, an array can fit well: the ID is used directly as an index. If IDs are very large, sparse integers such as `10`, `1000000`, `987654321` for only a few students, allocating an array of nearly a billion slots just to store three values wastes memory. A hash table or sparse mapping structure is usually more reasonable.

Note: a "sparse array" can be represented using a hash table or a list of index-value pairs. In that case, the `O(1)` property of **contiguous array access** does not automatically carry over unchanged to every sparse representation.

### 8.1. Role of Index Mapping in Other Structures

- **Stack using an array:** the top position is typically `A[size-1]`; `push` appends at the end, `pop` removes the last element. With an appropriate growth policy, `push` is amortized `O(1)`.
- **Queue using a circular array:** logical position `i` maps to physical slot `(head+i) mod capacity`; thus enqueue/dequeue at the front does not require shifting all elements.
- **Binary heap using an array:** with 0-based indexing, node `i` has children at `2i+1` and `2i+2` if those indices are still less than `size`; the parent of `i>0` is `(i-1)//2`. The array representation exploits the nearly complete shape of the heap.
- **Graph using an adjacency matrix:** cell `M[u][v]` represents the relationship between two vertices `u,v`; this is a mapping from a **vertex index pair** to a value such as `true/false` or a weight. A `V×V` matrix typically requires `O(V^2)` space even when there are few edges.
- **Graph adjacency list:** the neighbors of a vertex can be stored in a dynamic array; "list" in the name does not mandate a linked list. The storage choice affects traversal and edge-update costs.

Therefore, understanding arrays at the index-mapping level not only helps use arrays correctly, but also helps explain many more complex data structures.

## 9. Worked Example: Daily Statistics

An application records sales for the `7` days of the week, ordered from day 0 to day 6:

```python
sales = [120, 80, 150, 100, 90, 180, 130]

# Valid index domain is 0..6
assert len(sales) == 7
assert sales[0] == 120
assert sales[6] == 130

sales[3] = 110             # update Wednesday's sales
weekly_total = sum(sales)  # must traverse 7 elements
```

We can view the data as a mapping:

```text
0 → 120    1 → 80     2 → 150    3 → 110
4 → 90     5 → 180    6 → 130
```

Because day indices are integers, contiguous, and clearly bounded, an array representation is natural. Retrieving sales for a valid day `i` can be done in `O(1)`; computing the weekly total requires `O(n)` for `n` days.

If the requirement changes to "store sales by arbitrary string store codes", then a **hash table** may fit better than an array that must convert string codes into indices itself. If we add the ability to **insert a day in the middle** while preserving order, we must account for the `O(n)` shifting cost of a dynamic array.

## 10. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "An array with `n` elements has last index `n`." | With 0-based indexing, the last index is `n-1`; `A[n]` is out of bounds. |
| "Two different indices must hold two different values." | A mapping does not require values to be unique; `A[0]` can equal `A[2]`. |
| "An allocated slot is definitely a valid logical element." | A dynamic array can have `capacity>size`; only `0≤i<size` belongs to the logical index domain. |
| "Writing `A[i]=x` is the same as inserting `x` at index `i`." | Writing replaces in place and keeps length unchanged; inserting increases length and can shift subsequent indices. |
| "`A[i]` is always an `O(i)` read operation." | A contiguous array locates the slot directly in `O(1)`; `O(i)` traversal applies to linked lists. |
| "A single `append` to a dynamic array is always `O(1)`." | A buffer reallocation can take `O(n)`; `O(1)` is an **amortized** result under an appropriate growth policy. |
| "The values of a Python `list` all sit contiguously in memory." | CPython `list` stores contiguous **references**; the pointed-to objects may live elsewhere. |
| "A multidimensional array is necessarily stored as one flat contiguous block." | Layout depends on language and representation; nested lists may consist of multiple separate regions. |
| "An index always identifies the same element across all insertions/deletions." | Insertions/deletions can shift positions; an index identifies a position **in the current state**. |

### 10.1. Classic Programming Bug: Off-by-One

```python
values = [4, 8, 12]

# Wrong: range(len(values) + 1) produces an extra i = 3, causing IndexError.
# for i in range(len(values) + 1):
#     print(values[i])

# Right: range(3) produces indices 0, 1, 2.
for i in range(len(values)):
    print(values[i])
```

An *off-by-one* error occurs when confusing the **half-open** interval `[0,n)` with the closed interval `[0,n]`. The `[0,n)` convention is very helpful because the number of indices equals `n`, and an empty array has domain `[0,0)`.

### 10.2. Values and References Can Differ

If each slot stores a **reference to a mutable object**, two indices can point to **the same object**:

```python
rows = [[] for _ in range(3)]  # three independent sublists
rows[0].append("A")
assert rows == [["A"], [], []]

shared = [[]] * 3              # repeats three references to the same list
shared[0].append("A")
assert shared == [["A"], ["A"], ["A"]]
```

In the `shared` case, each index still maps to exactly **one reference**; the surprise lies in those references pointing to the same mutable object. This distinction is especially useful when storing trees, graphs, or nested objects in arrays.

## 11. Self-Practice

**Exercise 1 — Index Domain.** Given `A=[5,10,15,20,25]`. Determine `I`, `A[0]`, `A[4]` and explain why `A[5]` is invalid under 0-based indexing.

*Hint:* `I={0,1,2,3,4}`; the two values are `5` and `25`, respectively; `5\notin I`.

**Exercise 2 — Updating a Mapping.** Starting from `A=[2,4,6,8]`, perform `set(A,2,99)`. Write the new mapping and state the preservation condition for unmodified elements.

*Hint:* `A'=[2,4,99,8]`; `A'[j]=A[j]` for all `j≠2`.

**Exercise 3 — Addressing.** A contiguous array region has starting address `2048`, and each slot is `8` bytes long. Compute the address of `A[5]` and the length condition for this index to be valid.

*Hint:* `2048 + 5×8 = 2088`; requires `n≥6`.

**Exercise 4 — Replace or Insert?** Given `A=[10,20,30]`. Compare the result of `A[1]=15` with inserting `15` at index `1` into a dynamic array.

*Hint:* Replacing gives `[10,15,30]` (length 3); inserting gives `[10,15,20,30]` (length 4), shifting `20` and `30`.

**Exercise 5 — Multidimensional Array.** A flat row-major matrix has `4` rows and `6` columns. Compute the offset of `A[2][4]`, and state whether index pair `(4,2)` is valid.

*Hint:* `offset=2×6+4=16`; `(4,2)` is invalid because the row index must be less than `4`.

**Exercise 6 — Cost Analysis.** A system stores millions of integers in order, frequently accesses them by index, and only appends at the end. Why is a dynamic array usually more suitable than a singly linked list?

*Hint:* Array index access is `O(1)` instead of `O(n)` worst-case traversal; appending at the end is `O(1)` amortized with an appropriate growth policy; array traversal also typically benefits from good locality.

**Exercise 7 — Structure Choice.** You need to map a small number of very large, non-contiguous integer keys to customer records. Should you allocate an array of length equal to the largest key plus one?

*Hint:* Generally no: an overly wide and sparse index domain wastes memory. A hash table or sparse mapping structure can be used instead.

---

**Key Takeaway:** An array is understood first and foremost as a **mapping from a valid index domain to elements**. Contiguous representation enables `O(1)` indexed slot lookup; replacement preserves the index domain, while insertion/deletion changes the positional mapping and usually requires shifting elements. A solid grasp of index domains, length, capacity, invariants, and execution costs is the foundation for using arrays properly and deciding when to choose other data structures.
