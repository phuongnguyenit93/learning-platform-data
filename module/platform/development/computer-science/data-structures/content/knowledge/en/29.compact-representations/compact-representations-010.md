# Sparse Matrices Using Coordinate Triplets, CSR, and CSC

A **sparse matrix** is a matrix in which most elements are zero. Storing the entire matrix as a two-dimensional array reserves space for every entry even though most carry no information. Compact representations store only the non-zero elements together with their positions. Three common formats are **Coordinate list (COO/triplet)**, **Compressed Sparse Row (CSR)**, and **Compressed Sparse Column (CSC)**. COO is convenient for data ingestion and construction; CSR compresses by row for efficient row reads and matrix-vector multiplication; CSC compresses by column for convenient column access and column-wise processing.

This lesson belongs to the **Compact Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while analyzing invariants and time/space costs to choose appropriate structures. We will represent the same matrix in COO, CSR, and CSC, verify index-array invariants, convert between formats, implement matrix-vector multiplication, and analyze when to choose each format.

## 1. Why Are Sparse Matrix Representations Needed?

Consider a matrix A with m rows and n columns. The matrix has m × n total positions, yet only z non-zero elements, where z is typically much smaller than m × n.

For example, a 10,000 × 10,000 matrix has 100 million entries. If only 200,000 elements are non-zero, storing the full matrix dedicates most of memory to zeros. A sparse representation stores only the non-zero values and position metadata.

Domains where sparse matrices commonly arise:
- Graphs: adjacency matrices of large graphs with few edges.
- Machine learning: feature matrices where each sample has only a few non-zero attributes.
- Systems of linear equations: sparse coefficient matrices.
- Image processing and scientific computing: grid or simulation data with large zero regions.
- Recommender systems: user–item matrices with few ratings relative to total pairs.

## 2. Dense Matrix vs. Sparse Matrix

A **dense representation** stores every element in row/column order, including zeros. If each value uses b bytes, the data memory is:

\[
M_{\text{dense}}=mnb.
\]

A **sparse representation** stores only the z non-zero elements and metadata to locate them. Memory depends on z, the number of rows/columns, and the width of index types.

| Characteristic | Dense | Sparse |
| --- | --- | --- |
| Values stored | m × n | z non-zero elements |
| Single-cell access | O(1) | Depends on format and indices |
| Traverse all entries | O(mn) | No need to visit zeros |
| Traverse non-zeros | O(mn) | O(z) |
| Best suited for | Dense matrices | Matrices with many zeros |

Sparse is not always smaller. If z is close to m × n, index metadata makes sparse representations larger than dense ones. The decision must weigh density, index types, value types, and common operations.

## 3. Notation and Conventions

In this lesson:

- m: number of rows.
- n: number of columns.
- z: number of stored non-zero elements.
- A[i,j]: element at row i, column j.
- Row and column indices use **0-based indexing** in examples.
- A canonical matrix stores no explicit zeros and no duplicate entries at the same coordinates.

Some libraries allow explicit zeros or duplicate coordinates. However, normalizing the matrix before computation makes structures easier to verify: sum duplicate entries at the same coordinates, then drop any zero sums.

## 4. Coordinate List (COO or Triplet)

COO stores each non-zero element as a triplet:

\[
(row,\ col,\ value).
\]

For example, the record (2, 4, 7) means A[2,4] = 7.

A matrix with z non-zero elements is stored in three arrays of equal length:
- **rows[k]**: row index of the k-th element.
- **cols[k]**: column index of the k-th element.
- **values[k]**: value of the k-th element.

~~~text
Matrix A:
0  4  0  0
0  0  7  0
3  0  0  0

COO:
rows   = [0, 1, 2]
cols   = [1, 2, 0]
values = [4, 7, 3]
~~~

Each position k across the three arrays jointly describes one element. COO is not required to be sorted, though sorting by (row, col) makes converting to CSR and deduplicating easier.

## 5. Pros and Cons of COO

COO is simple because each element stores its row, column, and value directly.

Pros:
- Easy to construct when input data arrives as coordinate tuples.
- Convenient to add entries by appending to the three arrays.
- Easy to read, debug, and exchange between pipeline stages.
- Easy to sort or merge duplicate coordinates.

Cons:
- Every element must store both a row index and a column index.
- Quickly retrieving a single row or column typically requires scanning many or all z records unless an auxiliary index exists.
- Duplicate coordinates and explicit zeros must be normalized before certain operations.
- Not optimal for repeated row-by-row or column-by-column loops.

COO is commonly used as an ingestion format or an intermediate format for building CSR/CSC.

## 6. Example Matrix in COO Form

Consider a 5 × 6 matrix:

~~~text
A =
[ 0  4  0  0  0  0 ]
[ 0  0  0  7  0  0 ]
[ 3  0  0  0  0  0 ]
[ 0  0  0  0  0  2 ]
[ 0  0  5  0  0  0 ]
~~~

Five non-zero coordinates:

| k | row | col | value |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 1 | 4 |
| 1 | 1 | 3 | 7 |
| 2 | 2 | 0 | 3 |
| 3 | 3 | 5 | 2 |
| 4 | 4 | 2 | 5 |

Therefore:

~~~python
rows   = [0, 1, 2, 3, 4]
cols   = [1, 3, 0, 5, 2]
values = [4, 7, 3, 2, 5]
~~~

We have m = 5, n = 6, and z = 5. A dense representation must store 30 values; COO stores 5 values along with 10 indices.

## 7. CSR: Compressed Sparse Row

**CSR** compresses coordinates by row. It uses three arrays:

- **values**: non-zero values, laid out contiguously row by row.
- **col_idx**: column index corresponding to each value.
- **row_ptr**: starting position of each row in `values` and `col_idx`.

Row i occupies the slice:

\[
row\_ptr[i]\le k<row\_ptr[i+1].
\]

The length of row i is:

\[
row\_ptr[i+1]-row\_ptr[i].
\]

`row_ptr` has m+1 elements. The final element `row_ptr[m]` equals z.

## 8. CSR of the 5 × 6 Example

For the matrix in the previous section, values are already grouped by row:

~~~text
values  = [4, 7, 3, 2, 5]
col_idx = [1, 3, 0, 5, 2]
row_ptr = [0, 1, 2, 3, 4, 5]
~~~

Interpretation:

| Row i | Start | End (exclusive) | Columns | Values |
| ---: | ---: | ---: | --- | --- |
| 0 | 0 | 1 | [1] | [4] |
| 1 | 1 | 2 | [3] | [7] |
| 2 | 2 | 3 | [0] | [3] |
| 3 | 3 | 4 | [5] | [2] |
| 4 | 4 | 5 | [2] | [5] |

For example, row 3 uses `values[3:4]`, so it has one element: column 5, value 2. An empty row is represented by two consecutive equal pointers.

## 9. Invariants of CSR

Canonical CSR must satisfy these conditions:

1. len(values) = len(col_idx) = z.
2. len(row_ptr) = m + 1.
3. row_ptr[0] = 0.
4. row_ptr is non-decreasing: row_ptr[i] <= row_ptr[i+1].
5. row_ptr[m] = z.
6. Every col_idx[k] lies in [0,n).
7. Within each row, col_idx is typically sorted in ascending order for canonical form.
8. Each coordinate (row, col) appears at most once.
9. No explicit zeros are stored under the canonical convention.

Condition 4 allows empty rows. For example, `row_ptr = [0, 2, 2, 4]` means row 1 has no non-zero elements.

These invariants help catch array mismatch errors, bad pointers, and out-of-bounds accesses.

## 10. Why Is CSR Efficient for Row Operations?

CSR stores all elements of a row as one contiguous slice. Therefore:
- Traversing the non-zero elements of a row only reads the corresponding slice.
- Computing row sums or row-vector products can execute sequentially.
- Computing A × x skips all zero entries.

For a vector x of n elements, the result y has m elements:

\[
y_i=\sum_{k=row\_ptr[i]}^{row\_ptr[i+1]-1}
values[k]\cdot x[col\_idx[k]].
\]

The full matrix-vector multiplication visits each non-zero element once, taking O(m+z) time including output initialization, or O(z) once the output array is ready.

## 11. CSC: Compressed Sparse Column

**CSC** is analogous to CSR but compresses by column. It also uses three arrays:

- **values**: non-zero values, laid out contiguously column by column.
- **row_idx**: row index of each value.
- **col_ptr**: starting position of each column.

Column j occupies the slice:

\[
col\_ptr[j]\le k<col\_ptr[j+1].
\]

The length of column j is `col_ptr[j+1] - col_ptr[j]`. `col_ptr` has n+1 elements and `col_ptr[n] = z`.

CSC is a column-oriented representation, so traversing a column is as efficient as traversing a row in CSR.

## 12. CSC of the 5 × 6 Example

Grouping non-zero elements by column:

~~~text
values  = [3, 4, 5, 7, 2]
row_idx = [2, 0, 4, 1, 3]
col_ptr = [0, 1, 2, 3, 4, 4, 5]
~~~

Interpretation:

| Column j | Start | End (exclusive) | Rows | Values |
| ---: | ---: | ---: | --- | --- |
| 0 | 0 | 1 | [2] | [3] |
| 1 | 1 | 2 | [0] | [4] |
| 2 | 2 | 3 | [4] | [5] |
| 3 | 3 | 4 | [1] | [7] |
| 4 | 4 | 4 | [] | [] |
| 5 | 4 | 5 | [3] | [2] |

Column 4 has no non-zero elements, so `col_ptr[4] == col_ptr[5] == 4`. Row indices within each column are typically sorted in ascending order.

## 13. Invariants of CSC and Vector Multiplication

CSC has invariants symmetric to CSR:

1. len(values) = len(row_idx) = z.
2. len(col_ptr) = n + 1.
3. col_ptr[0] = 0.
4. col_ptr is non-decreasing.
5. col_ptr[n] = z.
6. Every row_idx[k] lies in [0,m).
7. Row indices within each column are typically ascending.
8. No duplicate coordinates or explicit zeros in canonical form.

For a vector x of m elements, the multiplication y = xᵀA produces a result vector of n elements:

\[
y_j=\sum_{k=col\_ptr[j]}^{col\_ptr[j+1]-1}
values[k]\cdot x[row\_idx[k]].
\]

Each non-zero element is visited once, costing O(n+z), or O(z) if the output is already initialized.

## 14. Comparing COO, CSR, and CSC

| Criterion | COO/Triplet | CSR | CSC |
| --- | --- | --- | --- |
| Grouped by | Optional; typically stores individual coordinates | Row | Column |
| Index arrays | rows, cols | col_idx, row_ptr | row_idx, col_ptr |
| Main arrays | 3 | 3 | 3 |
| Pointer array size | None | m+1 | n+1 |
| Row traversal | Needs scan or auxiliary index | Very convenient | Less convenient |
| Column traversal | Needs scan or auxiliary index | Less convenient | Very convenient |
| Build from triplets | Direct | Needs grouping/sorting by row | Needs grouping/sorting by column |
| Typical use | Data ingestion and construction | Row operations, A×x | Column operations, xᵀA |

CSR and CSC store the same number of values z and the same number of per-element auxiliary indices. The main difference is compression axis and pointer array size: CSR has m+1 elements, CSC has n+1 elements.

## 15. Converting COO to CSR

To convert triplets to canonical CSR:

1. Validate that coordinates lie within matrix bounds.
2. Merge duplicate coordinates by summing values.
3. Drop coordinates whose sum is 0 if using canonical format.
4. Sort by (row, col).
5. Count non-zero elements in each row into `row_ptr[row+1]`.
6. Compute a prefix sum to produce the starting position of each row.
7. Write `col_idx` and `values` in the sorted order.

After the prefix sum step, `row_ptr[i]` is the total number of elements in rows before i. Because triplets were sorted by row then col, column indices within each row are also in ascending order.

## 16. Converting CSR to CSC

CSC can be built directly from COO, or converted from CSR by counting per column:

1. Create `col_ptr` of n+1 elements, initially 0.
2. For each `col_idx[k]`, increment the counter at `col_ptr[col_idx[k]+1]`.
3. Compute the prefix sum of `col_ptr`.
4. Create `row_idx` and `values_csc` arrays of size z.
5. Iterate through CSR rows in order. For each element at column c, take the next write position for column c from a temporary cursor array.
6. Write row r to `row_idx`, value to `values_csc`, and increment the temporary cursor.

If rows are traversed in ascending order, `row_idx` values within each CSC column are written in ascending order. This conversion takes O(m+n+z) time and O(m+n+z) space for the output arrays and temporary cursors.

## 17. Complexity of Common Operations

Let z be the number of non-zero elements:

| Operation | COO | CSR | CSC |
| --- | --- | --- | --- |
| Append triplet at end | O(1) amortized | Inconvenient; may require shifting/repacking | Inconvenient; may require shifting/repacking |
| Traverse all non-zeros | O(z) | O(m+z) | O(n+z) |
| Traverse one row | O(z) by scanning | O(1 + row non-zeros) to locate and traverse | Typically requires scanning |
| Traverse one column | O(z) by scanning | Typically requires scanning | O(1 + column non-zeros) to locate and traverse |
| Multiply A×x | O(z+m) after accumulating by row | O(z+m) | Possible in O(z+m) with column access; different accumulation pattern |
| Multiply xᵀA | O(z+n) after accumulating by column | Possible in O(z+n) with row access | O(z+n) |
| Convert to another format | Needs grouping/sorting | O(m+n+z) to CSC | O(m+n+z) to CSR |

The single-row/column traversal bounds assume valid indices and pointers are given. Looking up an arbitrary coordinate in CSR/CSC is not automatically O(1); if indices within a slice are sorted, binary search takes O(log d), where d is the number of non-zeros in that row/column.

## 18. Memory Cost and Break-Even Point

Assume:
- Each value uses b_v bytes.
- Each index uses b_i bytes.
- z is the number of non-zero elements.

Approximate data memory:

\[
M_{\text{COO}}=z(b_v+2b_i).
\]

\[
M_{\text{CSR}}=z(b_v+b_i)+(m+1)b_i.
\]

\[
M_{\text{CSC}}=z(b_v+b_i)+(n+1)b_i.
\]

Dense requires:

\[
M_{\text{dense}}=mn b_v.
\]

For example, with 8-byte values and 4-byte indices:
- COO uses about 16z bytes.
- CSR uses about 12z + 4(m+1) bytes.
- CSC uses about 12z + 4(n+1) bytes.
- Dense uses 8mn bytes.

These are payload estimates; they exclude object overhead, alignment, allocator, or library metadata. With 64-bit indices, b_i doubles from 4 to 8 bytes. For very small or nearly dense matrices, sparse formats may not save memory.

## 19. Python Implementation: Normalizing COO, Building CSR/CSC, and Matrix-Vector Multiplication

The example below uses tuple (rows, cols, values) for COO and tuple (values, indices, pointer) for CSR/CSC. The normalization function merges duplicate coordinates by addition and drops zero sums.

~~~python
def coo_to_csr(n_rows, n_cols, triplets):
    if n_rows < 0 or n_cols < 0:
        raise ValueError("Invalid matrix dimensions")

    accumulated = {}
    for row, col, value in triplets:
        if type(row) is not int or type(col) is not int:
            raise TypeError("Row/column indices must be integers")
        if not 0 <= row < n_rows or not 0 <= col < n_cols:
            raise IndexError("Coordinates out of matrix bounds")
        accumulated[(row, col)] = accumulated.get((row, col), 0) + value

    # Canonical: each coordinate once, no explicit zeros stored.
    entries = [
        (row, col, value)
        for (row, col), value in accumulated.items()
        if value != 0
    ]
    entries.sort(key=lambda item: (item[0], item[1]))

    values = []
    col_idx = []
    row_ptr = [0] * (n_rows + 1)

    for row, col, value in entries:
        values.append(value)
        col_idx.append(col)
        row_ptr[row + 1] += 1

    for row in range(n_rows):
        row_ptr[row + 1] += row_ptr[row]

    return values, col_idx, row_ptr


def csr_matvec(n_rows, n_cols, values, col_idx, row_ptr, vector):
    if len(vector) != n_cols:
        raise ValueError("Vector must have n_cols elements")
    if len(values) != len(col_idx) or len(row_ptr) != n_rows + 1:
        raise ValueError("Inconsistent CSR arrays")

    result = [0] * n_rows
    for row in range(n_rows):
        total = 0
        for k in range(row_ptr[row], row_ptr[row + 1]):
            total += values[k] * vector[col_idx[k]]
        result[row] = total
    return result


def csr_to_csc(n_rows, n_cols, values, col_idx, row_ptr):
    z = len(values)
    if len(col_idx) != z or len(row_ptr) != n_rows + 1:
        raise ValueError("Inconsistent CSR arrays")

    col_ptr = [0] * (n_cols + 1)
    for col in col_idx:
        if not 0 <= col < n_cols:
            raise IndexError("col_idx out of bounds")
        col_ptr[col + 1] += 1

    for col in range(n_cols):
        col_ptr[col + 1] += col_ptr[col]

    next_position = col_ptr[:-1].copy()
    row_idx = [0] * z
    csc_values = [0] * z

    for row in range(n_rows):
        for k in range(row_ptr[row], row_ptr[row + 1]):
            col = col_idx[k]
            dest = next_position[col]
            row_idx[dest] = row
            csc_values[dest] = values[k]
            next_position[col] += 1

    return csc_values, row_idx, col_ptr


triplets = [
    (0, 1, 4),
    (1, 3, 7),
    (2, 0, 3),
    (3, 5, 2),
    (4, 2, 5),
    (0, 1, 0),  # Explicit zero dropped.
]

values, col_idx, row_ptr = coo_to_csr(5, 6, triplets)
assert values == [4, 7, 3, 2, 5]
assert col_idx == [1, 3, 0, 5, 2]
assert row_ptr == [0, 1, 2, 3, 4, 5]

result = csr_matvec(
    5, 6,
    values, col_idx, row_ptr,
    [1, 2, 3, 4, 5, 6],
)
assert result == [8, 28, 3, 12, 15]

csc_values, row_idx, col_ptr = csr_to_csc(
    5, 6, values, col_idx, row_ptr
)
assert csc_values == [3, 4, 5, 7, 2]
assert row_idx == [2, 0, 4, 1, 3]
assert col_ptr == [0, 1, 2, 3, 4, 4, 5]
~~~

In `csr_to_csc`, iterating rows in ascending order also keeps row indices within each column in ascending order. If the input CSR is not canonical, normalize or sort it before relying on this ordering invariant.

## 20. Common Mistakes, Format Selection, and Self-Check Questions

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Confusing row count m with column count n | Allocating wrong pointer array size | CSR has m+1 pointers; CSC has n+1 |
| Forgetting last pointer equals z | Missing reads or out-of-bounds access | Verify row_ptr[m] == z, col_ptr[n] == z |
| Assuming pointers always strictly increase | Fails on empty rows/columns | Pointers only need to be non-decreasing |
| Not merging duplicate coordinates | One cell has multiple records, operations miscount | Sum duplicates by convention |
| Keeping unintended explicit zeros | Increases z and unnecessary cost | Drop zeros after merging if semantics allow |
| Using CSR for heavy column operations | Must scan many rows | Choose CSC or add a column index |
| Using CSC for heavy row operations | Inconvenient row access | Choose CSR |
| Thinking insertion into CSR is always O(1) | May require shifting and rebuilding arrays | Use COO for ingestion then convert |
| Ignoring index type | Index overflow on large matrices | Choose 32-bit/64-bit based on z, m, n |
| Thinking sparse is always smaller than dense | Metadata may exceed savings | Compute actual memory and density |

**Selection process:**
1. Count m, n, and z; compute density z/(m*n) if m×n does not overflow.
2. Identify primary operations: ingestion, row traversal, column traversal, vector multiplication, or updates.
3. Use COO when data arrives as coordinates or is still under construction.
4. Convert to CSR if most operations traverse rows or compute A×x.
5. Convert to CSC if most operations traverse columns or compute xᵀA.
6. Choose index bit widths large enough to represent row indices, column indices, and total z.
7. Normalize duplicates and explicit zeros according to problem semantics.
8. Measure memory and time on real workloads; if the matrix is dense, consider a dense format.

**Self-check questions:**
1. When is a matrix called sparse?
2. Which fields does COO store for a non-zero element?
3. Which three arrays does CSR use and how is a row identified?
4. Why does `row_ptr` have m+1 elements?
5. How does CSC differ from CSR in compression direction and pointer array?
6. Why can a pointer array contain two consecutive equal values?
7. Why is CSR convenient for A×x?
8. Why is CSC convenient for xᵀA?
9. What steps are needed to convert COO to CSR?
10. How can CSR be converted to CSC in O(m+n+z)?
11. Why must duplicate coordinates be merged?
12. When can explicit zeros be removed?
13. How does memory for COO, CSR, and CSC depend on m, n, z, and index width?
14. Why can a sparse representation be larger than dense for a lightly sparse matrix?
15. If a workload performs heavy row and column traversals equally, what options should be considered?

**Key takeaways:** COO stores (row, col, value) directly and is convenient for building; CSR groups elements by row with `row_ptr`, `col_idx`, `values`; CSC groups by column with `col_ptr`, `row_idx`, `values`. CSR suits row traversal and A×x, while CSC suits column traversal and xᵀA. Both use O(z+m) or O(z+n) index/value memory, whereas COO uses O(z) triplets. Validate pointers, index bounds, duplicate coordinates, and explicit zeros before computation, and compare actual cost against a dense matrix.
