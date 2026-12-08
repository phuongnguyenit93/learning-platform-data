# Jagged Arrays and Irregular Multidimensional Representations

## 1. When Data Is Multidimensional but Rows Differ in Length

A **jagged array** (or *ragged array*) is a structure with multiple rows where **each row can hold a different number of elements**. Simply put, it is an outer array containing multiple subarrays. Unlike a rectangular matrix, a jagged array does not require every row to have the same number of columns.

For example, a class with four groups whose student counts are 3, 1, 4, and 0:

```text
Group 0: [An, Bình, Chi]             (3 elements)
Group 1: [Dung]                      (1 element)
Group 2: [Hà, Khôi, Lan, Minh]       (4 elements)
Group 3: []                          (0 elements)
```

There is no reason to reserve four slots for every group when one group has only one student. A jagged array lets you represent each group's length directly:

```python
groups = [
    ["An", "Bình", "Chi"],
    ["Dung"],
    ["Hà", "Khôi", "Lan", "Minh"],
    [],
]

print(len(groups))                 # 4 rows
print([len(row) for row in groups]) # [3, 1, 4, 0]
print(groups[2][1])                # Khôi
```

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, jagged arrays connect array concepts with linked lists, stacks, queues, hash tables, trees, heaps, and especially **graphs**. The goal is not only writing `a[i][j]`, but understanding **per-row length invariants**, memory representations, and time–space tradeoffs when choosing a data structure.

After this lesson, you will be able to:

1. Distinguish rectangular arrays, jagged arrays, and sparse representations.
2. Access, traverse, and mutate rows of varying lengths without out-of-bounds access.
3. Estimate storage usage and complexity for common operations.
4. Convert a jagged array into a **1D value array plus offset table** when contiguous data layout is needed.
5. Choose suitable representations for graph adjacency lists, triangular data, and variable-sized groups of elements.

## 2. Logical Model: Outer Array, Inner Arrays, and Indices

Suppose a jagged array has `R` rows. Let `L_i` be the number of elements in row `i` and:

\[
N=\sum_{i=0}^{R-1} L_i
\]

where `N` is the **actual total number of elements** across all rows. A valid element access must satisfy **both**:

\[
0\le i<R,\qquad 0\le j<L_i
\]

The two indices `i` and `j` select the **row** and the **position within that row**, respectively. There is no shared column bound across all rows unless they happen to have equal length.

For `rows = [[4, 7], [], [8, 9, 10]]`:

```text
                Column index
                0   1   2
Row 0          [4,  7]             L₀ = 2
Row 1          []                  L₁ = 0
Row 2          [8,  9, 10]         L₂ = 3

R = 3; N = 2 + 0 + 3 = 5
rows[0][1] = 7
rows[2][2] = 10
rows[1][0] is invalid
```

Each **row's length** is part of the data specification. An empty row is valid whenever the application allows a group with zero elements; that is different from a missing row or a `None` value.

### 2.1. Structure in Memory

In languages treating subarrays as separate objects (such as nested `list`s in Python or `int[][]` in Java), the outer array typically holds **references** to the rows; rows can be allocated at different memory locations:

```text
Outer array
┌─────────┬─────────┬─────────┐
│ ref 0   │ ref 1   │ ref 2   │
└────┬────┴────┬────┴────┬────┘
     │         │         │
     ▼         ▼         ▼
   [4, 7]     []       [8, 9, 10]
```

The diagram depicts **logical links**, making no guarantees about byte addresses or sizes. A rectangular 2D array can also be implemented as an array of references; hence **logical shape** must be distinguished from **machine-level implementation**.

In Python, a `list` holds object references; it does not automatically pack integers into a contiguous 64-bit integer array. If contiguous layout and fixed element size are required, consider specialized array types or a flat buffer.

### 2.2. Invariants to Maintain

A valid jagged array in the Python examples below maintains:

- The outer array has exactly `R` rows.
- Every element of the outer array is an accepted row container, including empty containers.
- Column index `j` is only used when `0 <= j < len(rows[i])`.
- If application rules require **each row to be independent**, two row slots must not accidentally point to the same mutable list.
- If an offset table or total-element metadata is kept, it must be updated consistently whenever a row's length changes.

These are **representation invariants**. An application may also impose domain invariants, such as each row being sorted, unique IDs, or row `i` always having exactly `i + 1` elements.

## 3. Distinguishing Three Multidimensional Data Organizations

| Characteristic | Rectangular Matrix | Jagged Array | Sparse Representation |
| --- | --- | --- | --- |
| Columns per row | Equal by specification | May differ | Often models a large logical index space while storing only needed cells |
| Stored data | May allocate slots for all `R × C` | Stores actual elements of each row | Stores only non-default or explicitly populated entries |
| Access characteristics | Uniform column bound | Must check length of the corresponding row | May need index lookup or search among stored entries |
| Example | Image with fixed width and height | Student rosters across groups | Matrix with mostly zero entries |
| Notable cost | `R × C` elements if stored densely | `N` elements plus per-row info | Values plus coordinate metadata |

**A jagged array is not synonymous with a sparse matrix.** For example, a row 1,000 slots long containing 999 zeros can still be stored in full as a jagged-array row. A sparse representation can store only nonzero elements together with their indices. The two ideas can be combined in specialized structures, yet they solve different problems.

A jagged array also **differs from a list of rows padded with 0 or `None`**. Padding values can be mistaken for valid data; if padding is used, you must store each row's true length or a reliable sentinel/mask.

### Example: How Many Slots Are Saved Compared to a Rectangular Matrix?

Given four rows of lengths `[2, 5, 0, 3]`:

- Actual total elements: `N = 2 + 5 + 0 + 3 = 10`.
- If padded into a `4 × 5` rectangular matrix, `20` slots are needed.
- There are `20 - 10 = 10` padding slots, equaling `50%` of the rectangular matrix's cells.

A jagged array can reduce the number of **data slots**, yet it incurs outer-array overhead, per-row headers, and spare capacity if each row is a dynamic array. Therefore, you cannot conclude total RAM bytes are always lower purely by counting slots above.

## 4. Safe Access and Traversal

### 4.1. Validating Both Dimensions

In Python, a negative index accesses elements from the end of a list. If the application specification **accepts only non-negative indices**, check that explicitly rather than relying on `IndexError`.

```python
rows = [[4, 7], [], [8, 9, 10]]

def at(rows, i, j):
    if not 0 <= i < len(rows):
        raise IndexError(f"Row {i} does not exist")
    if not 0 <= j < len(rows[i]):
        raise IndexError(f"Column {j} does not exist in row {i}")
    return rows[i][j]

print(at(rows, 0, 1))       # 7
print(at(rows, 2, 2))       # 10
# at(rows, 1, 0)          # IndexError: row 1 is empty
```

Never use a single variable `columns = len(rows[0])` to traverse all rows. The first row might be the shortest, the longest, empty, or absent altogether.

### 4.2. Traversing by Each Row's Length

```python
rows = [[4, 7], [], [8, 9, 10]]

total = 0
for i, row in enumerate(rows):
    for j, value in enumerate(row):
        print(f"rows[{i}][{j}] = {value}")
        total += value

print(total)                  # 38
```

In this example, the outer loop visits `R` rows and the inner loop visits `N` elements. Total time complexity is:

\[
T=O(R+N)
\]

If every row is non-empty, `N >= R` and it simplifies to `O(N)`; however, when many rows are empty, the cost of iterating over the rows still exists, so `O(R+N)` is more complete.

### 4.3. Per-Row Statistics and Shape Checking

```python
def describe(rows):
    lengths = [len(row) for row in rows]
    return {
        "rows": len(rows),
        "lengths": lengths,
        "elements": sum(lengths),
        "max_length": max(lengths, default=0),
        "rectangular": len(set(lengths)) <= 1,
    }

print(describe([[1, 2], [], [3]]))
# {'rows': 3, 'lengths': [2, 0, 1],
#  'elements': 3, 'max_length': 2, 'rectangular': False}
```

Here `rectangular` only indicates that **all rows have equal length**. Having zero rows is treated as satisfying equal-length by this function's convention, not implying a matrix with a specific column count.

## 5. Creating and Updating Jagged Arrays

### 5.1. Creating Independent Rows: Avoiding Aliasing Bugs

In Python, list multiplication repeats **references** to the same element. Therefore:

```python
# Wrong if the three rows must be independent.
bad = [[]] * 3
bad[0].append(42)
print(bad)                    # [[42], [42], [42]]
print(bad[0] is bad[1])       # True

# Right: each iteration creates a new list.
good = [[] for _ in range(3)]
good[0].append(42)
print(good)                   # [[42], [], []]
print(good[0] is good[1])     # False
```

Similarly, if you create a rectangular matrix via `[[0] * c] * r`, rows end up sharing the same list. Use a list comprehension to allocate each row separately.

### 5.2. Appending, Deleting, and Resizing Rows

```python
groups = [["An", "Bình"], [], ["Chi"]]

groups[1].append("Dung")        # Row 1 grows from length 0 to 1
groups.append(["Hà", "Lan"])     # Add new row
groups[0].insert(1, "Khôi")     # Insert into middle of row 0
removed = groups[2].pop()       # Pop last element of row 2

print(removed)                 # Chi
print(groups)
# [['An', 'Khôi', 'Bình'], ['Dung'], [], ['Hà', 'Lan']]
```

When rows are backed by dynamic arrays, typical costs are:

| Operation | Typical Time | Explanation |
| --- | --- | --- |
| Read `rows[i][j]` at valid indices | `O(1)` | Direct two-level array access |
| Check `len(rows[i])` | `O(1)` | Container stores or quickly determines length |
| Append at end of row via `append` | `O(1)` amortized | Occasionally reallocates and copies row, taking `O(L_i)` |
| Insert/delete in middle of row `i` | `O(L_i)` | May need to shift remaining elements |
| Append a row at end of outer array | `O(1)` amortized | Outer array occasionally expands |
| Insert a row into middle of outer array | `O(R)` | Must shift row references |
| Traverse all rows and elements | `O(R+N)` | Visits each row and each element |

These bounds apply to **dynamic-array containers** with basic operations; do not assume identical costs for every language or storage layout. If a row is a linked list, indexed access can cost `O(L_i)`.

### 5.3. An Important Point About Copying

A shallow copy of the outer array via `rows.copy()` creates a new outer list while sharing the same **inner rows**:

```python
original = [[1], [2, 3]]
shallow = original.copy()
shallow[0].append(9)

print(original)                # [[1, 9], [2, 3]]
```

If you need independent rows while **elements inside each row may be shared**, copy each row:

```python
copied_rows = [row.copy() for row in original]
copied_rows[0].append(10)
print(original[0])             # [1, 9]
```

If elements are **nested mutable objects** that must also be independent, you need a deep copy or selective copying policy. Copying more increases time, memory, and peak RAM usage.

## 6. Java Example: `int[][]` Is an Array of Arrays

In Java, `int[][]` can represent a jagged array because each inner `int[]` has its own length. For primitive `int` elements, each row's data lives in an `int[]` subarray, while the outer array holds references to those subarrays.

```java
public class JaggedExample {
    public static void main(String[] args) {
        int[][] scores = new int[3][];
        scores[0] = new int[] {8, 9, 7};
        scores[1] = new int[] {};
        scores[2] = new int[] {10};

        int sum = 0;
        for (int i = 0; i < scores.length; i++) {
            for (int j = 0; j < scores[i].length; j++) {
                sum += scores[i][j];
            }
        }
        System.out.println(sum);  // 34
    }
}
```

Note: after `new int[3][]`, row references are initially `null` until assigned. Every row must be initialized before reading `scores[i].length` or `scores[i][j]`. An **empty row** (array of length 0) is a valid state and differs from a **`null` row**.

When all rows have the same length `C`, Java also allows `new int[R][C]`; this creates rows of equal initial length yet is still an array of subarrays. Therefore, do not equate "currently equal row lengths" with "a single contiguous 2D memory block".

## 7. Flat Representation: Value Array + Offset Table

An array of arrays is convenient when rows change independently, yet many small containers carry per-object management and allocation overhead. When data is **built once and read many times**, all elements can be packed into one contiguous 1D array alongside **start offsets for each row**.

Example:

```text
rows = [[4, 7], [], [8, 9, 10]]

values  = [4, 7, 8, 9, 10]
offsets = [0, 2, 2, 5]
           │  │  │  └── end of row 2
           │  │  └───── start of row 2
           │  └──────── start of row 1 (empty)
           └─────────── start of row 0

Row i = values[offsets[i] : offsets[i + 1]]
```

With `R` rows, the offset table requires **`R + 1` integers**. The invariants are:

\[
\begin{aligned}
&\text{offsets}[0] = 0,\\
&0\le \text{offsets}[i]\le \text{offsets}[i+1],\\
&\text{offsets}[R] = N,\\
&L_i=\text{offsets}[i+1]-\text{offsets}[i].
\end{aligned}
\]

Two consecutive equal offsets mean the corresponding row is empty.

### 7.1. Converting to a Flat Representation

```python
rows = [[4, 7], [], [8, 9, 10]]

values = []
offsets = [0]
for row in rows:
    values.extend(row)
    offsets.append(len(values))

print(values)                 # [4, 7, 8, 9, 10]
print(offsets)                # [0, 2, 2, 5]

def get_flat(values, offsets, i, j):
    row_count = len(offsets) - 1
    if not 0 <= i < row_count:
        raise IndexError("Invalid row index")
    first, after_last = offsets[i], offsets[i + 1]
    if not 0 <= j < after_last - first:
        raise IndexError("Invalid column index")
    return values[first + j]

print(get_flat(values, offsets, 2, 1))  # 9
```

When accessing a cell via `offsets[i] + j`, locating the element is `O(1)` if both `values` and `offsets` support constant-time indexing. To iterate over row `i`, use the **half-open** range from `offsets[i]` to `offsets[i + 1]`; taking a slice like `values[a:b]` in Python creates a new list and copies references, so iterate by index if you want to save temporary memory.

### 7.2. Costs and Limits

| Characteristic | Array of Separate Rows | Flat Array + Offsets |
| --- | --- | --- |
| Asymptotic space | `O(R+N)` | `O(R+N)` |
| Allocations | May allocate separately for many rows | Fewer, larger storage blocks with suitable buffers |
| Sequential traversal of many elements | Rows may be scattered | Data can be contiguous, favorable for locality |
| Read cell `(i, j)` | `O(1)` if each row is a direct-access array | `O(1)` after checking offsets |
| Append to end of arbitrary row | Typically `O(1)` amortized via row's dynamic array | May have to shift subsequent data and update offsets |
| Read-heavy, rarely changing data | Convenient | Often suitable for reducing overhead and bulk transfer |

Inserting `k` elements into the middle of `values` in a standard flat representation can require shifting `O(N)` elements and updating `O(R)` offsets. If data always grows at the **last row**, appending to `values` and updating the last offset is easier, though capacity management policy still matters.

**Relation to CSR (*Compressed Sparse Row*):** CSR for sparse matrices likewise uses `row_ptr`/offsets to partition data by row, yet must add **column indices** for stored entries because many logical columns are omitted. A standard jagged array stores all positions `j=0..L_i-1` in each row and thus needs no extra column-index array. The two row-boundary ideas are closely related, while the data semantics differ.

## 8. Application 1: Graph Adjacency Lists

A graph with `V` vertices typically has a different number of neighbors per vertex. An adjacency list is a natural example of a jagged array:

```text
Vertex A → [B, C]
Vertex B → [D]
Vertex C → [B, D, E]
Vertex D → []
Vertex E → [A]
```

A directed graph encoded with integer indices:

```python
# 0=A, 1=B, 2=C, 3=D, 4=E
adj = [
    [1, 2],       # A → B, C
    [3],          # B → D
    [1, 3, 4],    # C → B, D, E
    [],           # D has no outgoing edges
    [0],          # E → A
]

for vertex, neighbors in enumerate(adj):
    print(vertex, "->", neighbors)
```

If `E` is the number of directed edges, the adjacency list stores a total of `E` neighbor entries across `V` rows: `O(V+E)` space, excluding object/allocation overhead. In an undirected graph, an edge is typically recorded in the adjacency list of **both endpoints**, so total entries can be `2E`.

Compared to an adjacency matrix using `O(V^2)` cells, an adjacency list saves space on **sparse graphs**. However, checking whether vertex `u` has an edge to `v` by scanning its neighbor list normally costs `O(\deg(u))`; using a `set` per row can improve lookup to expected `O(1)` at the cost of hash-table overhead. Choosing a representation must weigh the **dominant operations**, not just slot counts.

### BFS Traversal on an Adjacency List

```python
from collections import deque

def bfs(adj, start):
    if not 0 <= start < len(adj):
        raise IndexError("Invalid starting vertex")

    visited = [False] * len(adj)
    visited[start] = True
    queue = deque([start])
    result = []

    while queue:
        u = queue.popleft()
        result.append(u)
        for v in adj[u]:
            if not visited[v]:
                visited[v] = True
                queue.append(v)
    return result

print(bfs(adj, 0))             # [0, 1, 2, 3, 4]
```

Assuming all vertex indices in the adjacency list are valid and each vertex is marked when enqueued, BFS over the reachable component achieves `O(V + E)` worst-case time and uses `O(V)` auxiliary space for `visited`, the queue, and the output. The jagged array stores neighbors; the queue enforces FIFO processing order.

## 9. Application 2: Triangular Data and Dynamic Programming

In many dynamic programming problems, row `i` has only `i + 1` states. **Pascal's triangle** can be represented as a jagged array without allocating unused cells of a square matrix.

```python
def pascal(height):
    if height < 0:
        raise ValueError("height must be non-negative")
    triangle = []
    for i in range(height):
        row = [1] * (i + 1)
        if i >= 2:
            previous = triangle[i - 1]
            for j in range(1, i):
                row[j] = previous[j - 1] + previous[j]
        triangle.append(row)
    return triangle

for row in pascal(5):
    print(row)
# [1]
# [1, 1]
# [1, 2, 1]
# [1, 3, 3, 1]
# [1, 4, 6, 4, 1]
```

For height `h`, the actual number of cells is:

\[
N=1+2+\cdots+h=\frac{h(h+1)}{2}.
\]

With an `h × h` square matrix, total cells are `h^2`, leaving `h(h-1)/2` unused cells. Both approaches have asymptotic `O(h^2)` space, yet the jagged array saves padded cells by a constant factor and clearly expresses the valid state domain.

To optimize further when an algorithm only needs the **previous row to compute the next row**, you can retain just two rows or one array updated in the proper direction. That is a different **algorithmic space** choice: you no longer retain the entire triangle once old rows are discarded.

## 10. Application 3: Grouped Data and Irregular Higher Dimensions

Beyond 2D: a department may have multiple **courses**, each course multiple **groups**, and each group a different number of submitted assignments:

```python
submissions = [
    [                  # Course 0
        [2, 1, 0],      # Group 0: three students
        [3],            # Group 1: one student
    ],
    [                  # Course 1
        [],             # Group 0: no students yet
        [1, 4],         # Group 1: two students
        [2],            # Group 2: one student
    ],
]

for course_index, course in enumerate(submissions):
    for group_index, group in enumerate(course):
        print(course_index, group_index, len(group))
```

At each dimension, the bound of the next index **depends on the chosen branch**. You cannot assume fixed dimensions `D_0 × D_1 × D_2` as in a rectangular multidimensional array. When serializing over an API or saving to a file, record the grouping structure explicitly or store offsets sufficient to restore boundaries at every level.

For very complexly shaped data, consider objects with named fields instead of deeply nested lists that are hard to read. Jagged arrays fit best when nested levels genuinely represent **ordered sequences**.

## 11. Common Mistakes and How to Avoid Them

### Mistake 1 — Iterating Using the First Row's Length

```python
rows = [[1], [2, 3, 4]]
# Wrong: misses elements in the second row.
for row in rows:
    for j in range(len(rows[0])):
        print(row[j])

# Right: iterate according to the current row itself.
for row in rows:
    for value in row:
        print(value)
```

### Mistake 2 — Assuming Every Row Has at Least One Element

`rows[i][0]` raises an error if row `i` is empty. Before reading the first or last element, check `if rows[i]: ...` or enforce a non-empty-row rule and validate inputs upfront.

### Mistake 3 — Sharing One Mutable Row

`rows = [[]] * R` shares a single list; mutating any row affects all of them. Use `[[] for _ in range(R)]` to create independent rows.

### Mistake 4 — Confusing Padding with Real Data

`0`, empty strings, or `None` may be valid data. If using a padded rectangular matrix, store **actual lengths** or a separate mask rather than blindly filtering out all zeros.

### Mistake 5 — Assuming Subarrays Are Contiguous with Each Other

In an array of arrays, each row may be allocated separately. Never treat the whole structure as one contiguous block to pass directly as a dense rectangular matrix without verifying the layout or converting to a flat buffer.

### Mistake 6 — Forgetting to Update Offsets When Row Sizes Change

In `values + offsets`, inserting an element into row `i` requires adjusting offsets for all subsequent rows. To avoid leaving the data half-updated, encapsulate mutating operations inside a function or class managing both arrays.

### Mistake 7 — Evaluating Memory Solely by Big-O

Array-of-rows and flat-array-plus-offsets both use `O(R + N)` space, yet differ in allocation counts, object headers, padding, spare capacity, and locality. Benchmark on representative data before concluding which saves more memory or runs faster.

## 12. Choosing the Right Representation

When designing a system, answer in order:

1. **Is the data truly irregular?** If every row has equal length and bulk operations dominate, a rectangular matrix may be simpler.
2. **Do rows change length independently and frequently?** If so, an array of rows makes growing or mutating individual groups more convenient.
3. **Do you need to scan millions of elements sequentially?** A flat buffer with offsets can improve locality and reduce per-container overhead.
4. **How tight is the memory budget?** Count `N`, `R`, spare capacity, element objects, indices, allocator overhead, and peak RAM during rebuilds.
5. **Which invariants must always hold?** E.g., independent rows; non-decreasing offsets; valid vertex targets for edges; row lengths matching DP state domains.
6. **What queries are needed?** Indexed lookup, row-end append, mid-row insert, neighbor traversal, or element search? Weigh the cost of the actual operations used.

**Practical tip:** start with a simple representation with clear invariants and easy testing; switch to a flat representation or specialized structure when profiling shows significant memory or allocation cost.

## 13. Self-Check Exercises

1. Given `rows = [[5, 6], [], [7, 8, 9], [10]]`. Identify `R`, each `L_i`, total `N`, and list valid indices for row 2. Explain why `rows[1][0]` is invalid.
2. With `R = 5` and row lengths `[1, 0, 4, 2, 3]`, if converted to a rectangular matrix padded to the longest row, how many padding slots are there? Why does that count not tell you the exact RAM difference?
3. Write a function `count_even(rows)` counting even numbers by iterating over actual elements and handling empty rows. Analyze time in terms of `R` and `N`.
4. Why is `[[]] * 4` unsuitable for creating four graph adjacency lists if the lists must be independent? Write the right way to create them.
5. Convert `[[10, 11, 12], [], [20], [30, 31]]` to `values` and `offsets`. Compute the index in `values` corresponding to row 3, column 1.
6. Explain the tradeoff of using an adjacency list instead of an adjacency matrix for sparse graphs. If an application continuously checks for edge `u → v`, how might the neighbor storage be changed?
7. One jagged array has rows whose lengths change very frequently, while another is used for read-only analytics. Would you use the same representation for both or different ones? State the invariants and costs to consider.

## 14. Takeaways

**Jagged arrays** represent rows with individual lengths; total actual elements are `N = ΣL_i` and `rows[i][j]` is valid when `0 <= i < R`, `0 <= j < L_i`. With an array of rows, appending/deleting within a row is convenient, yet shared references and allocation costs must be controlled. With a **flat buffer + offsets**, data can be contiguous and lower-overhead, yet mid-array row updates may require shifting elements and maintaining offsets. The final choice must rest on the problem's **invariants, operations, and time and space complexity**.
