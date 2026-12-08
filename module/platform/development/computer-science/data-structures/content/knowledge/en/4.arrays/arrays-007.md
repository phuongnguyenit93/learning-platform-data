# Multidimensional Arrays and Row-Major vs. Column-Major Flattening

When looking at a scoreboard, image, or matrix, we usually picture data arranged in **rows** and **columns**. However, a contiguous region of memory has addresses increasing in a single dimension. To store a multidimensional array in that memory, a program needs a rule converting coordinates such as `(row, column)` into a **linear position**. Two classic rules are **row-major order** and **column-major order**.

This lesson belongs to the **Arrays** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course provides foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/space complexity to choose the right structure. Here, we examine how multidimensional arrays are represented, compute positions and addresses accurately, and understand why **traversal order** affects performance even when Big-O complexity stays the same.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **logical shape** and **physical memory layout**.
2. Compute the position of element `A[i][j]` under row-major and column-major storage, including when indices do not start at `0`.
3. Convert backward from a linear position to row/column coordinates and generalize to three or more dimensions.
4. Use **strides** to describe contiguous arrays, padded arrays, and sliced views.
5. Distinguish contiguous rectangular arrays from arrays of variable-length rows and pointer arrays.
6. Explain the role of **cache locality** when choosing loop order.
7. Write flattening and unflattening functions while preserving values, shape, and access bounds.

## 2. What Is a Multidimensional Array?

A **one-dimensional array** uses one index, such as `a[k]`. A **two-dimensional array** uses two indices, such as `A[i][j]`, with `i` as row and `j` as column. A **three-dimensional array** uses `T[i][j][k]`; higher dimensions follow the same principle.

For example, a matrix with **2 rows and 3 columns**:

```text
          column j
          0    1    2
       ┌────┬────┬────┐
row 0  │ 10 │ 11 │ 12 │
  i    ├────┼────┼────┤
    1  │ 20 │ 21 │ 22 │
       └────┴────┴────┘

Shape = (2, 3); total elements = 2 × 3 = 6
```

For a *rectangular array*, every row has the same number of columns. Letting `R` denote row count, `C` denote column count, and indices start at `0`, valid indices must satisfy:

\[
0\le i<R,\qquad 0\le j<C.
\]

**Shape `(R, C)`** is the logical description of dimensions and their sizes. **Layout** specifies which element is placed next to which in memory. Two arrays with the exact same shape and values can have completely different layouts.

> Convention throughout this lesson: 0-based indexing, fixed-size elements, and initially assuming a **contiguous buffer without padding**. Variants with other base indices, padding, or views are examined separately.

## 3. Why Flatten?

A contiguous memory region holds elements as a linear sequence:

```text
linear position p:    0    1    2    3    4    5
                    ┌────┬────┬────┬────┬────┬────┐
contiguous memory:  │    │    │    │    │    │    │
                    └────┴────┴────┴────┴────┴────┘
```

**Flattening** has two related meanings:

- **Index mapping:** computing `p` from `(i, j)` to locate where an element sits in the buffer. This requires only multiplication/addition and **makes no copy of the data**.
- **Creating a 1D sequence:** reading elements according to a rule and building a new 1D list/buffer. Copying all `R × C` elements takes `Θ(RC)` time and typically `Θ(RC)` new space.

Some APIs can return a 1D **view** sharing memory with the original array when layout permits; other cases must copy. Thus, the word "flatten" does **not by itself imply** whether new memory is allocated.

## 4. Flattening by Row — Row-Major Order

**Row-major** places all elements of row `0` first, then row `1`, continuing to the last row. Within each row, elements are stored left to right.

```text
2 × 3 Array:              Row-major buffer:
┌────┬────┬────┐          ┌────┬────┬────┬────┬────┬────┐
│ 10 │ 11 │ 12 │     →    │ 10 │ 11 │ 12 │ 20 │ 21 │ 22 │
├────┼────┼────┤          └────┴────┴────┴────┴────┴────┘
│ 20 │ 21 │ 22 │             0    1    2    3    4    5
└────┴────┴────┘
```

Since each row has `C` elements, reaching row `i` skips `i × C` elements. Then we advance `j` elements inside the row. Formula:

\[
\boxed{p_{\mathrm{row}}(i,j)=iC+j}.
\]

Example with `R = 2`, `C = 3`:

- `A[0][2] = 12` sits at `0 × 3 + 2 = 2`.
- `A[1][0] = 20` sits at `1 × 3 + 0 = 3`.
- `A[1][2] = 22` sits at `1 × 3 + 2 = 5`.

If each element occupies `s` bytes and the first address is `base`, the element address is:

\[
\boxed{\mathrm{addr}_{\mathrm{row}}(i,j)=\mathrm{base}+(iC+j)s}.
\]

With 4-byte integers and `base = 1000` (in bytes), `A[1][2]` is at address `1000 + 5 × 4 = 1020`. This address is an arithmetic offset example, not a real program address.

### Recovering Coordinates from Linear Position

Given `p` in `0 ≤ p < R × C` and `C > 0`:

\[
i=\left\lfloor\frac{p}{C}\right\rfloor,\qquad j=p\bmod C.
\]

For example, in a 2 × 3 array, `p = 4` corresponds to `i = 4 // 3 = 1`, `j = 4 % 3 = 1`, i.e., `A[1][1]`.

## 5. Flattening by Column — Column-Major Order

**Column-major** places all elements of column `0` first, then column `1`, continuing to the last column. Within each column, elements are stored top to bottom.

```text
2 × 3 Array:              Column-major buffer:
┌────┬────┬────┐          ┌────┬────┬────┬────┬────┬────┐
│ 10 │ 11 │ 12 │     →    │ 10 │ 20 │ 11 │ 21 │ 12 │ 22 │
├────┼────┼────┤          └────┴────┴────┴────┴────┴────┘
│ 20 │ 21 │ 22 │             0    1    2    3    4    5
└────┴────┴────┘
```

Since each column has `R` elements, reaching column `j` skips `j × R` elements. Then we advance `i` elements down the column. Formula:

\[
\boxed{p_{\mathrm{col}}(i,j)=jR+i}.
\]

Example with `R = 2`, `C = 3`:

- `A[1][0] = 20` sits at `0 × 2 + 1 = 1`.
- `A[0][2] = 12` sits at `2 × 2 + 0 = 4`.
- `A[1][2] = 22` sits at `2 × 2 + 1 = 5`.

Byte address when element size is `s`:

\[
\boxed{\mathrm{addr}_{\mathrm{col}}(i,j)=\mathrm{base}+(jR+i)s}.
\]

### Recovering Coordinates from Linear Position

Given `p` in `0 ≤ p < R × C` and `R > 0`:

\[
i=p\bmod R,\qquad j=\left\lfloor\frac{p}{R}\right\rfloor.
\]

In the column-major buffer above, `p = 4` corresponds to `(i, j) = (0, 2)`, i.e., `A[0][2]`.

### Side-by-Side Comparison

| Coordinate | Value | Row-major Position | Column-major Position |
|---|---:|---:|---:|
| `(0, 0)` | `10` | `0` | `0` |
| `(0, 1)` | `11` | `1` | `2` |
| `(0, 2)` | `12` | `2` | `4` |
| `(1, 0)` | `20` | `3` | `1` |
| `(1, 1)` | `21` | `4` | `3` |
| `(1, 2)` | `22` | `5` | `5` |

**Key conclusion:** both storage orders hold **all six values** and represent the **exact same logical matrix**. What changes is the **ordering of values in memory**, so access formulas must match the actual layout.

## 6. Writing Mapping and Unflattening Functions for 2D Arrays

The Python example below explicitly distinguishes the two orders. It validates rectangular shape, index bounds, and dimensions for recovery.

```python
def row_major_offset(i, j, rows, cols):
    if not (0 <= i < rows and 0 <= j < cols):
        raise IndexError("Index out of range")
    return i * cols + j


def column_major_offset(i, j, rows, cols):
    if not (0 <= i < rows and 0 <= j < cols):
        raise IndexError("Index out of range")
    return j * rows + i


def flatten_2d(matrix, order="row"):
    rows = len(matrix)
    cols = len(matrix[0]) if rows else 0
    if any(len(row) != cols for row in matrix):
        raise ValueError("All rows must have the same length")

    if order == "row":
        return [matrix[i][j] for i in range(rows) for j in range(cols)]
    if order == "column":
        return [matrix[i][j] for j in range(cols) for i in range(rows)]
    raise ValueError("order must be 'row' or 'column'")


def unflatten_2d(flat, rows, cols, order="row"):
    if rows < 0 or cols < 0 or len(flat) != rows * cols:
        raise ValueError("Dimensions do not match data")
    if order not in ("row", "column"):
        raise ValueError("Invalid order")

    result = [[None for _ in range(cols)] for _ in range(rows)]
    for i in range(rows):
        for j in range(cols):
            p = i * cols + j if order == "row" else j * rows + i
            result[i][j] = flat[p]
    return result


matrix = [[10, 11, 12], [20, 21, 22]]
row_flat = flatten_2d(matrix, "row")
column_flat = flatten_2d(matrix, "column")

print(row_flat)     # [10, 11, 12, 20, 21, 22]
print(column_flat)  # [10, 20, 11, 21, 12, 22]
print(unflatten_2d(column_flat, 2, 3, "column"))
# [[10, 11, 12], [20, 21, 22]]
```

**Invariant of flatten/unflatten:** for every valid `(i, j)`, the element at `flat[offset(i,j)]` must equal `matrix[i][j]`. Changing `order` during unflattening without rearranging the data in `flat` misinterprets element positions even though the element count matches.

The new-list functions above perform `R × C` reads/writes, taking **`Θ(RC)` time** and **`Θ(RC)` auxiliary space** for the output list. Computing `offset(i,j)` alone takes `O(1)` arithmetic operations assuming indices fit in a machine word. For arrays holding Python objects, the new sequence holds **references** to element objects; it does not deep-copy nested objects.

**Zero-sized dimensions:** if `R = 0` or `C = 0`, the total element count is 0 and the flattened result is an empty sequence. From an empty sequence alone, you cannot infer whether the shape was `(0, 5)`, `(3, 0)`, or `(0, 0)`. Accurate recovery requires **storing the shape separately**. The Python function above returns an empty array for `R = 0`, and can produce `R` empty rows when `C = 0`.

## 7. Three-Dimensional Arrays and the General N-Dimensional Formula

A 3D array has shape `(D₀, D₁, D₂)` and elements `T[i₀][i₁][i₂]`. Picture it as `D₀` slices, each containing a `D₁ × D₂` matrix. A flattening convention must specify which dimension varies fastest in memory.

### Row-Major in 3 Dimensions

The **last** dimension `i₂` varies fastest, followed by `i₁`, and finally `i₀`:

\[
\boxed{p_{\mathrm{row}}=i_0(D_1D_2)+i_1D_2+i_2
=((i_0D_1)+i_1)D_2+i_2}.
\]

If shape is `(2, 3, 4)`, coordinate `(1, 0, 2)` has position:

\[
p_{\mathrm{row}}=1(3\times4)+0\times4+2=14.
\]

### Column-Major in 3 Dimensions

The **first** dimension `i₀` varies fastest, followed by `i₁`, and finally `i₂`:

\[
\boxed{p_{\mathrm{col}}=i_0+D_0i_1+(D_0D_1)i_2
=i_0+D_0(i_1+D_1i_2)}.
\]

With the same shape `(2, 3, 4)` and coordinate `(1, 0, 2)`:

\[
p_{\mathrm{col}}=1+2\times0+(2\times3)\times2=13.
\]

The same logical coordinate sits at two different positions under the two flattening conventions.

### Generalization

For shape `D = (D₀, D₁, …, Dₖ₋₁)`, coordinate `i = (i₀, i₁, …, iₖ₋₁)`, and all `Dₜ > 0`:

\[
\boxed{p_{\mathrm{row}}=\sum_{t=0}^{k-1}i_t\prod_{u=t+1}^{k-1}D_u},
\]

\[
\boxed{p_{\mathrm{col}}=\sum_{t=0}^{k-1}i_t\prod_{u=0}^{t-1}D_u}.
\]

An empty product is taken as `1`. Total element count is `N = D₀ × D₁ × … × Dₖ₋₁`. For multidimensional arrays, **there is no need to prebuild a lookup table**; positions can be computed via multiplications and additions.

```python
def flat_offset(indices, shape, order="row"):
    if len(indices) != len(shape) or not shape:
        raise ValueError("One index per dimension is required")
    if any(d <= 0 for d in shape):
        raise ValueError("This example requires every dimension size > 0")
    if any(i < 0 or i >= d for i, d in zip(indices, shape)):
        raise IndexError("Index outside shape")

    if order == "row":
        offset = 0
        for i, d in zip(indices, shape):
            offset = offset * d + i
        return offset

    if order == "column":
        offset = 0
        stride = 1
        for i, d in zip(indices, shape):
            offset += i * stride
            stride *= d
        return offset

    raise ValueError("order must be 'row' or 'column'")


print(flat_offset((1, 0, 2), (2, 3, 4), "row"))     # 14
print(flat_offset((1, 0, 2), (2, 3, 4), "column"))  # 13
```

With `k` dimensions, computing the offset from scratch with a loop takes `O(k)` arithmetic operations. In most practical applications, `k` is small and fixed, so this is usually treated as **constant cost with respect to total elements N**. Index calculations must be checked for overflow in languages with fixed-width integers.

## 8. Stride: A More Flexible Layout Description

The **stride** of a dimension is the displacement in memory when that dimension's index increments by `1` while all other indices stay fixed. Strides can be measured in **elements** or **bytes**; always state the unit.

For a contiguous, unpadded `R × C` array:

| Layout | Row stride, in elements | Column stride, in elements | Offset of `(i,j)` |
|---|---:|---:|---|
| Row-major | `C` | `1` | `i × C + j` |
| Column-major | `1` | `R` | `i + j × R` |

The general expression for a `k`-dimensional array is:

\[
\boxed{\mathrm{offset}=\sum_{t=0}^{k-1}i_tS_t},
\]

where `Sₜ` is the stride of dimension `t` in elements. If strides are measured in bytes as `Bₜ`, the address is:

\[
\boxed{\mathrm{addr}=\mathrm{base}+\sum_{t=0}^{k-1}i_tB_t}.
\]

For 3D row-major `(D₀,D₁,D₂)`, the element stride vector is `(D₁D₂, D₂, 1)`. For column-major, it is `(1, D₀, D₀D₁)`.

### When Rows Have Padding

Suppose each logical row has `3` four-byte `int`s, yet the allocated buffer reserves **16 bytes per row** (12 bytes of data and 4 bytes of padding). Then:

```text
row 0: [a00][a01][a02][pad]   16 bytes
row 1: [a10][a11][a12][pad]   16 bytes
```

Byte strides can be `(16, 4)`; address `A[i][j] = base + 16i + 4j`. Using the tight row-major formula `base + (i × 3 + j) × 4` will be **wrong** for the second row because it ignores padding.

Padding commonly appears in image buffers with *row pitch*, memory-aligned data, or buffers allocated by libraries/hardware. Therefore, when receiving data from external APIs, use the **stride/pitch provided by the API** instead of assuming `columns × element_size`.

### Slicing or Transposing

A **view** can reinterpret memory without copying elements. For example:

- Slicing every other column yields a column stride greater than `1`.
- Reversed slicing can have a **negative** stride in libraries that support it.
- A **transpose** may simply swap the shape and strides of two axes, producing a view with a different access pattern.

Hence, **a 2D array is not necessarily contiguous from a view's logical perspective**. Reading `view[i,j]` still uses the offset calculation, yet flattening into a contiguous sequence in the new order sometimes requires **allocation and copying**. A view with negative strides must use the view's proper origin; you cannot always use the start of the backing buffer as `base`.

## 9. C Example: 2D Arrays and 1D Arrays

In C, declaring rectangular array `int grid[2][3]` creates an **array of 2 elements**, where each element is an **array of 3 integers**. Subarrays are stored contiguously in row order: `grid[0][0]`, `grid[0][1]`, `grid[0][2]`, then the next row. Such C arrays use **row-major** layout.

```c
#include <stdio.h>
#include <stddef.h>

int main(void) {
    int grid[2][3] = {
        {10, 11, 12},
        {20, 21, 22}
    };

    // Access properly using C 2D array syntax.
    for (size_t i = 0; i < 2; ++i) {
        for (size_t j = 0; j < 3; ++j) {
            printf("%d ", grid[i][j]);
        }
    }
    // Prints: 10 11 12 20 21 22
    return 0;
}
```

If managing **a flat buffer** in C and wanting a selectable layout, you can access it like this:

```c
#include <stddef.h>

size_t index_row(size_t i, size_t j, size_t rows, size_t cols) {
    (void)rows;              // Caller already validated i < rows, j < cols.
    return i * cols + j;
}

size_t index_col(size_t i, size_t j, size_t rows, size_t cols) {
    (void)cols;
    return j * rows + i;
}

// Example flat regions holding two rows and three columns:
int row_flat[6] = {10, 11, 12, 20, 21, 22};
int col_flat[6] = {10, 20, 11, 21, 12, 22};

// Same logical value A[1][0] = 20 under both layouts:
// row_flat[index_row(1, 0, 2, 3)] == 20;  // index = 3
// col_flat[index_col(1, 0, 2, 3)] == 20;  // index = 1
```

Both functions above **assume the caller validated indices and dimensions**, and that multiplications/additions do not overflow `size_t`. To allocate safely for `R × C` elements of size `s`, check whether `R × C × s` exceeds `SIZE_MAX` before multiplying/allocating. A correct formula does not prevent out-of-bounds access if `i,j` are invalid.

**Distinguishing pointer types:** `int grid[2][3]` when passed to a function usually decays to a pointer to an **array of 3 integers**, i.e., `int (*)[3]`, not `int **`. By contrast, an `int **` structure is typically a table of pointers to separately allocated rows; rows **do not have to** lie contiguously in memory. Do not cast arbitrarily between these two representations.

### Rectangular Arrays vs. Jagged Arrays

```text
Rectangular:            Jagged:
row 0: [1][2][3]        row 0: [1][2][3]
row 1: [4][5][6]        row 1: [4]
row 2: [7][8][9]        row 2: [5][6]
```

For a jagged array, there is no single fixed `C` across all rows. The formula `iC + j` **does not apply directly**. If you still want to pack the data into a flat sequence, you can use a **row-length array** or a **row-start offset array**. For instance, rows of lengths `[3,1,2]` have start offsets `[0,3,4]`, and element `j` of row `i` sits at `start[i] + j`, provided `j < length[i]`. This representation is very close to *compressed sparse row* (CSR) used for graphs/sparse matrices, though sparse storage also tracks column indices appropriately.

## 10. NumPy Example: Observable Orders and Strides

NumPy makes shapes, strides, and viewing data in different orders observable. In NumPy, `order="C"` typically denotes traversal where the **last index varies fastest**; `order="F"` denotes traversal where the **first index varies fastest**, following C and Fortran conventions.

```python
import numpy as np

a = np.array([[10, 11, 12], [20, 21, 22]], dtype=np.int32)

print(a.shape)               # (2, 3)
print(a.strides)             # Typically (12, 4) bytes for a C-contiguous array.
print(a.ravel(order="C"))   # [10 11 12 20 21 22]
print(a.ravel(order="F"))   # [10 20 11 21 12 22]

b = np.array(a, order="F")  # Create array with Fortran-contiguous layout.
print(b.shape)               # (2, 3)
print(b.strides)             # Typically (4, 8) bytes for int32.
print(b[1, 0])               # 20: logical coordinates unchanged.

t = a.T                      # Transpose: usually a view swapping shape/strides.
print(t.shape)               # (3, 2)
print(t.strides)             # Typically (4, 12) bytes.
```

The stride numbers above assume 4-byte `int32` elements and that `a` was allocated **C-contiguous** as shown; not every NumPy array has the same strides. You can inspect `a.flags.c_contiguous`, `b.flags.f_contiguous`, and `array.strides`.

Separate three concepts:

1. **Physical layout:** where elements actually sit, expressed via strides and backing storage.
2. **Traversal order:** the `order` argument in an operation like `ravel` specifies the order in which elements are read by index; the result may be a view or a copy depending on layout.
3. **Logical shape:** interpretation as `(R,C)`, keeping the same values `a[i,j]` when copied into another layout.

The `order` parameter in `reshape` governs the **element read/fill order by index**, so **do not assume** specifying `order="F"` always guarantees Fortran-contiguous memory for every result. If an external library requires a specific physical layout, check or convert the array via the appropriate API.

## 11. Access Order and Memory Locality

**Cache locality** describes the benefit when a program accesses nearby addresses within a short span of time. Processors typically load data from RAM into cache in **blocks (cache lines)**, so sequential access tends to be more favorable than jumping across large distances. Actual performance still depends on array size, implementation, compiler, hardware prefetching, machine architecture, and processing order.

For a **row-major** `R × C` array, `A[i][j]` and `A[i][j+1]` usually sit next to each other. Hence a *row-outer, column-inner* traversal steps through contiguous addresses:

```python
# Sequential traversal pattern for row-major storage.
for i in range(rows):
    for j in range(cols):
        process(a[i][j])
```

Conversely, if iterating *column-outer, row-inner*, incrementing `i` may jump by `C` elements, reducing locality for sufficiently large arrays:

```python
# Under row-major, incrementing i typically jumps across C elements.
for j in range(cols):
    for i in range(rows):
        process(a[i][j])
```

For a **column-major** array, the friendlier order is usually **column-outer, row-inner** because the row dimension has stride `1`.

| Memory Layout | Dimension with Stride `1` | Usually Favorable Traversal Order |
|---|---|---|
| Row-major | Column `j` | `for i` outer, `for j` inner |
| Column-major | Row `i` | `for j` outer, `for i` inner |

For example, in a 2D array with 1024 columns and 8-byte elements: under row-major, incrementing `j` advances **8 bytes**, whereas incrementing `i` with `j` fixed advances **8192 bytes**. This stride gap explains why loop order can strongly impact cache loads.

**Big-O may still be identical:** both traversals visit `R × C` elements, so under a constant-access-cost model both run in `Θ(RC)`. The difference lies in the real cost per access, especially when the array exceeds cache sizes. You cannot conclude one loop order is always faster in every language and problem: for example, Python nested lists are not equivalent to contiguous numeric arrays like C/NumPy.

### Tiling / Blocking Traversal

Some algorithms like **matrix multiplication** access data along multiple dimensions and repeatedly reuse elements. Partitioning matrices into small **blocks** helps keep active data in cache. This optimization is commonly called **blocking/tiling**. However, effective block sizes depend on hardware and layout; measure empirically, and preserve operation order if arithmetic constraints require it.

## 12. When Should You Convert Layout?

A system might read row-major data while a compute library expects column-major. Two choices exist:

**Option A — Keep memory unchanged, change access formula/strides.** Suitable if the library accepts shape and strides or views. Creating a view is typically cheap, though subsequent operations must handle non-contiguous layouts.

**Option B — Copy/rearrange data into another buffer.** If contiguous memory in the target layout is required, move each element to its new offset:

```python
def row_buffer_to_column_buffer(row_flat, rows, cols):
    if rows < 0 or cols < 0 or len(row_flat) != rows * cols:
        raise ValueError("Invalid shape")

    column_flat = [None] * (rows * cols)
    for i in range(rows):
        for j in range(cols):
            column_flat[j * rows + i] = row_flat[i * cols + j]
    return column_flat


print(row_buffer_to_column_buffer([10, 11, 12, 20, 21, 22], 2, 3))
# [10, 20, 11, 21, 12, 22]
```

With `N = R × C` elements, this buffer conversion takes **`Θ(N)` time** and allocates **`Θ(N)` space** for the new buffer, excluding nested object sizes if deep copying is needed. If converting once before performing many consecutive operations in the target layout, conversion cost can pay off. If only accessing a few elements, **copying the whole buffer is unnecessary**.

### Transpose Is Not the Same as Changing Layout

**Matrix transpose** turns shape `(R,C)` into `(C,R)` with `T[j,i] = A[i,j]`. **Converting row-major to column-major** keeps shape `(R,C)` and **keeps `A[i,j]` unchanged**, changing only physical element placement. Both may involve changing strides, yet their logical specifications differ.

For example, `[[10,11,12],[20,21,22]]` has transpose `[[10,20],[11,21],[12,22]]` with shape `(3,2)`. By contrast, **the same original matrix stored column-major** still has shape `(2,3)` and `A[1,0]` still equals `20`. Do not confuse the resulting byte sequences with shape and logical interpretation.

## 13. Common Mistakes with Multidimensional Arrays

| Mistake | Why Is It Wrong? | Prevention |
|---|---|---|
| Using `iR+j` for row-major | Row step must equal **column count `C`** | Use `iC+j` |
| Using `jC+i` for column-major | Column step must equal **row count `R`** | Use `jR+i` |
| Interpreting column-major data with row-major formula | Bytes are mapped to wrong coordinates | Pass layout/stride and shape together |
| Skipping index bounds checks | Offset can exceed buffer bounds | Verify `0≤i<R`, `0≤j<C` |
| Skipping overflow checks | `R×C×s` may exceed integer limits | Check before allocation and before offset math |
| Assuming all rows are contiguous | Pointer/jagged arrays can allocate rows separately | Verify actual representation |
| Ignoring padding/row pitch | `iC+j` misses byte stride of a row | Use stride/pitch provided by API |
| Confusing transpose with order conversion | Transpose changes logical shape; layout change preserves shape | Write transformation explicitly and check `A[i,j]` |
| Losing shape when flattening | A 1D sequence of `N` elements can belong to many shapes | Store shape and order alongside buffer |
| Assuming flatten is always cheap `O(1)` | Some APIs must make a `Θ(N)` copy | Check view/copy semantics and auxiliary space |

Additional note: when accessing arrays in bounds-checked environments, negative or out-of-range indices raise exceptions; in C/C++, out-of-bounds access typically causes **undefined behavior**, so do not expect an error message. When using GPUs, SIMD, or shared memory, platform alignment, thread ordering, and access rules must also be respected.

## 14. Choosing a Representation Based on Needs

Choosing row-major or column-major should depend on **how data is primarily accessed**, library compatibility, and conversion costs:

- **Row-by-row image processing:** row-major suits many row-scanning algorithms and row-buffered formats; however, check `row pitch` since images can have padding.
- **Linear algebra with libraries expecting Fortran-style data:** column-major can avoid copies when interfacing with those APIs.
- **Multidimensional arrays in machine learning:** beyond layout, distinguish **axis order** such as `(N,C,H,W)` vs. `(N,H,W,C)`. Reordering logical axes and changing physical storage order are two separate decisions.
- **Variable-length rows:** a jagged array or flat buffer with offsets may beat a rectangular array full of empty slots.
- **Balanced multi-axis access:** consider tiling, block-based layouts, or specialized layouts; no single simple linear layout optimizes every access pattern.

When designing an array API, document **shape**, **element type**, **strides (in bytes or elements)**, **contiguous layout vs. view**, **buffer ownership**, and **boundary handling**. These are the representation invariants algorithms rely upon.

## 15. Practice Exercises

**Exercise 1 — 2D Offset Calculation.** Array `A` has `R = 3` rows, `C = 4` columns. Compute the offset of `A[2][1]` in row-major and column-major. If each element is 8 bytes, what is the byte offset?

**Suggested Answer:** Row-major `2×4+1=9` elements, i.e., `72` bytes. Column-major `1×3+2=5` elements, i.e., `40` bytes.

**Exercise 2 — Recovering Coordinates.** A `4 × 5` array is stored row-major. What coordinate corresponds to `p = 13`? If that buffer were stored column-major, what would the coordinate be?

**Suggested Answer:** Row-major `(13//5, 13%5) = (2,3)`. Column-major `(13%4, 13//4) = (1,3)`.

**Exercise 3 — 3D Array.** Given shape `(2,3,4)` and coordinate `(1,0,2)`, compute the offset under both layouts.

**Suggested Answer:** Row-major `14`; column-major `13`. These are two positions of the same logical coordinate in two differently laid-out buffers.

**Exercise 4 — Stride and Padding.** An image has `100` rows, `3` byte channels per pixel, and `200` pixels per row. Each row is aligned to occupy `640` bytes. How is the address of pixel `(i, j)` computed if a pixel's channels are stored contiguously?

**Suggested Answer:** `base + 640i + 3j` is the byte address of the first channel of pixel `(i,j)`, for `0≤i<100`, `0≤j<200`. Using `base + (200i+j)×3` would be wrong because it skips `40` padding bytes per row.

**Exercise 5 — Traversal and Complexity.** Two loops both read all `R×C` elements of a row-major array, one by row and one by column. Does Big-O differ? Why can runtime differ?

**Suggested Answer:** Both visit `RC` elements, so `Θ(RC)` under the constant-access model. Row traversal typically accesses contiguous addresses with better cache utilization; column traversal may jump `C` elements on each step when the row changes.

**Exercise 6 — Transpose or Layout Change?** Given `[[1,2,3],[4,5,6]]`. Write: (a) the column-major buffer preserving shape `(2,3)`, (b) the transposed matrix and its shape.

**Suggested Answer:** (a) buffer `[1,4,2,5,3,6]`, still a `2×3` logical matrix; (b) matrix `[[1,4],[2,5],[3,6]]`, shape `(3,2)`.

## 16. Summary

Multidimensional arrays have **logical coordinates**, whereas contiguous memory is **one-dimensionally** addressed. For a 0-indexed `R×C` array, the core formulas are:

\[
\boxed{\text{row-major: }p=iC+j\qquad\text{column-major: }p=jR+i}.
\]

In higher dimensions, row-major makes the **last dimension** vary fastest; column-major makes the **first dimension** vary fastest. **Strides** generalize the formula to express padding, slices, transposes, and non-contiguous views. Creating a new flat buffer usually touches every element, while merely **computing an offset** is simple arithmetic.

Choosing the right layout lets algorithms exploit memory locality and avoid unnecessary conversions. Most importantly, always keep **shape, strides, storage order, index bounds, and buffer ownership** consistent: those are the conditions ensuring array operations are both **correct in result** and **efficient in time and memory**.
