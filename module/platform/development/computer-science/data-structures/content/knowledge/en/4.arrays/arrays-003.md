# How Element Addresses Are Computed in Contiguous Memory

An array is the foundational data structure for understanding how computers store and access elements. For an **actual array storing fixed-size elements in a contiguous region of memory**, the computer can compute the address of any element solely from its **starting address**, **index**, and **size per element**. That is the basis of `O(1)` indexed access.

This lesson belongs to the **Arrays** chapter in the data structures course. Understanding address layout makes it easier to analyze the difference between arrays and linked lists, recognize the benefits of memory locality, and evaluate the time costs, memory costs, and invariants of structures such as stacks, queues, heaps, hash tables, trees, and graphs when implemented on top of arrays.

After this lesson, you will be able to:

1. Compute element addresses in a 1D array with indexing starting at `0` or an arbitrary lower bound.
2. Compute addresses in a 2D array under **row-major** and **column-major** layouts, and extend to multidimensional arrays.
3. Explain how **stride**, **row pitch**, alignment, and padding affect address formulas.
4. Relate the formula to array access syntax and pointer arithmetic in C, while distinguishing value arrays from reference arrays.
5. Detect indexing errors, wrong element sizes, layout mismatches, and false assumptions about contiguous memory.

## 1. The Memory Model Used for Address Calculation

In the model commonly used to explain arrays, memory is a sequence of **addressable bytes**. A value may occupy multiple contiguous bytes; the element's address is the address of the first byte of the region holding that value.

Suppose array `A` consists of `n` elements of equal size `w` bytes, stored adjacently. Let `B` be the address of the first element, `A[0]`:

```text
Increasing addresses ─────────────────────────────────────────→

 B            B+w          B+2w          B+3w
 │             │             │             │
 ▼             ▼             ▼             ▼
┌─────────────┬─────────────┬─────────────┬─────────────┬─────┐
│    A[0]     │    A[1]     │    A[2]     │    A[3]     │ ... │
└─────────────┴─────────────┴─────────────┴─────────────┴─────┘
      w bytes       w bytes       w bytes       w bytes
```

There are three quantities (plus total count) to distinguish:

| Symbol | Meaning | Unit |
| --- | --- | --- |
| `B` | First-byte address of `A[0]` (base address) | Address |
| `i` | Logical index of the element | Elements, not bytes |
| `w` | Number of bytes reserved for one element | Bytes/element |
| `n` | Total number of elements in the array | Elements |

In an array of `n` elements of size `w`, the region holding the elements occupies `n × w` bytes. The starting address **immediately after the last element** in the model is `B + n × w`; that address does not belong to any element of the array.

**Scope of assumptions:** this formula applies directly when every element has a fixed size and is stored contiguously. In languages whose arrays store **references to objects**, only the reference slots may be contiguous; the referenced objects themselves can live elsewhere.

## 2. Formula for One-Dimensional Arrays

With 0-based indexing, the address formula is:

\[
\boxed{\operatorname{ADDR}(A[i]) = B + i\times w}
\]

Reason: before `A[i]` there are exactly `i` elements, each `w` bytes long, so the byte distance from `A[0]` to `A[i]` is `i × w`.

### Example: Computing the Address of `A[3]`

An array of `6` integers, assuming each occupies **4 bytes** and `A[0]` has hypothetical address `0x1000`:

```text
n = 6             w = 4 bytes
B = 0x1000       i = 3

ADDR(A[3]) = 0x1000 + 3 × 4
           = 0x1000 + 12 (decimal)
           = 0x100C (hexadecimal)
```

| Element | Offset from `B` (bytes) | Hypothetical Address |
| --- | ---: | --- |
| `A[0]` | `0` | `0x1000` |
| `A[1]` | `4` | `0x1004` |
| `A[2]` | `8` | `0x1008` |
| `A[3]` | `12` | `0x100C` |
| `A[4]` | `16` | `0x1010` |
| `A[5]` | `20` | `0x1014` |

The data region spans from byte `0x1000` through byte `0x1017`. `0x1018` is the position immediately past the data region, not a valid `A[6]` address for reading or writing. For an array with `n = 6`, valid indices are only `0` through `5`.

**Never assume every `int` is always 4 bytes.** The width of `int` depends on the platform and language implementation. In C, use `sizeof(int)` or `sizeof A[0]` to get the exact size in the running environment.

### Address Invariants of an Array

For a fixed-size-element array, the core properties are:

- `ADDR(A[0]) = B`.
- `ADDR(A[i+1]) - ADDR(A[i]) = w` for two valid adjacent elements.
- `ADDR(A[j]) - ADDR(A[i]) = (j-i) × w` in bytes, for valid `i`, `j`.
- Elements lie in index order within a contiguous region, and there are no elements outside `[0, n-1]`.

These properties explain both direct access and its limits: computing the address does not require stepping through preceding elements, yet the program **must check or ensure valid indices** before accessing.

## 3. When the First Index Is Not `0`

Some languages or algorithmic models allow arrays with a lower bound `L`, such as `A[-2]`, `A[-1]`, `A[0]`, `A[1]`, `A[2]`. When `B` is the address of the element at index `L`, we have:

\[
\boxed{\operatorname{ADDR}(A[i])=B+(i-L)\times w}
\]

where `L ≤ i ≤ U`, and the element count is `n = U-L+1`. Subtracting `L` converts the **logical index** into a **position relative to the first element**.

Example: array `A[-2..2]` with `w = 8` bytes, `ADDR(A[-2]) = 0x2000`:

```text
ADDR(A[1]) = 0x2000 + (1 - (-2)) × 8
           = 0x2000 + 24
           = 0x2018
```

If you mistakenly treat `B` as the address of `A[0]`, the result will be wrong. Therefore, when solving an address problem, the first question to ask is **"`B` points to which element?"**. In standard C arrays, the lower bound is always `0`.

## 4. How Does C Connect the Formula to Pointer Arithmetic?

In C, for an array `int a[N]`, the expression `a + i` uses **element-scaled pointer arithmetic**: C automatically multiplies `i` by `sizeof(int)` when computing the address. The program does not need to manually multiply `i` by the byte count and cast to `int *` to read data.

The following expressions point to the same element `a[i]` when `i` is valid:

```c
&a[i]
a + i

/* And the value of the element: */
a[i]
*(a + i)
```

A small C program you can run to observe this:

```c
#include <stdio.h>
#include <stddef.h>

int main(void) {
    int a[] = {10, 20, 30, 40, 50, 60};
    size_t n = sizeof a / sizeof a[0];
    size_t i = 3;

    if (i < n) {
        size_t byte_offset = i * sizeof a[0];

        printf("n = %zu\n", n);
        printf("sizeof a[0] = %zu byte\n", sizeof a[0]);
        printf("Offset A[%zu] = %zu byte\n", i, byte_offset);
        printf("&a[0] = %p\n", (void *)&a[0]);
        printf("&a[%zu] = %p\n", i, (void *)&a[i]);
        printf("a + i = %p\n", (void *)(a + i));
        printf("a[%zu] = %d\n", i, a[i]);
    }

    return 0;
}
```

Actual `%p` addresses depend on how the program is loaded, the operating system, and memory allocation; they do not need to match `0x1000` in the illustrative example. What to verify is that `&a[i]` and `a + i` yield the same address, and `byte_offset` equals `i × sizeof a[0]`.

**Distinguishing easily confused expressions:**

| Expression | Meaning |
| --- | --- |
| `a[i]` | Value/element at index `i`. |
| `&a[i]` | Address of element at index `i`. |
| `a + i` | Pointer shifted by `i` **elements**, not `i` bytes. |
| `sizeof a[0]` | Size of one element, in bytes. |
| `sizeof a` | Total size of the array object where `a` is genuinely an array, not a pointer. |

In a function parameter declared `void f(int a[])`, parameter `a` decays to a pointer `int *`; then `sizeof a` is the size of a **pointer**, no longer the size of the whole array. To know the element count, `n` usually must be passed separately.

**Access boundaries:** you may form the pointer `a + n` to the position immediately past the array, but you must not dereference `*(a + n)`. Accessing `a[-1]` or `a[n]` on a C array is undefined behavior; computing an address on paper does not make an out-of-bounds access valid.

## 5. Two-Dimensional Arrays: Row-Major Layout

A two-dimensional array has `R` rows and `C` columns with elements of size `w` bytes. In **row-major** order, all elements of row `0` are stored first, then row `1`, and so on:

```text
A has 3 rows × 4 columns (row-major)

Logical indices:
           c=0     c=1     c=2     c=3
   r=0    A[0,0]  A[0,1]  A[0,2]  A[0,3]
   r=1    A[1,0]  A[1,1]  A[1,2]  A[1,3]
   r=2    A[2,0]  A[2,1]  A[2,2]  A[2,3]

Linear storage order:
A[0,0], A[0,1], A[0,2], A[0,3],
A[1,0], A[1,1], A[1,2], A[1,3],
A[2,0], A[2,1], A[2,2], A[2,3]
```

To reach element `A[r][c]`, we must skip `r` full rows, each containing `C` elements, and then add `c` elements in the current row. Therefore:

\[
\boxed{\operatorname{ADDR}_{row}(A[r][c])=B+(r\times C+c)\times w}
\]

where `0 ≤ r < R`, `0 ≤ c < C`, and `B` is the address of `A[0][0]`. **The row length is `C`**, because `C` tells us how many elements to skip each time `r` increments; do not replace `C` with `R`.

### Example Address Calculation in a 3 × 4 Matrix

Suppose `R=3`, `C=4`, `w=4` bytes, `B=0x2000`. Address of `A[1][2]`:

```text
Linear position = 1 × 4 + 2 = 6
Offset          = 6 × 4 = 24 bytes
Address         = 0x2000 + 24 = 0x2018
```

A few addresses for comparison:

| Element | Linear Position | Offset (bytes) | Address |
| --- | ---: | ---: | --- |
| `A[0][0]` | `0` | `0` | `0x2000` |
| `A[0][3]` | `3` | `12` | `0x200C` |
| `A[1][0]` | `4` | `16` | `0x2010` |
| `A[1][2]` | `6` | `24` | `0x2018` |
| `A[2][3]` | `11` | `44` | `0x202C` |

In C, `int a[3][4]` is an **array of 3 elements, each of which is an array of 4 `int`s**. Rows are stored consecutively, so `sizeof a[0] == 4 * sizeof a[0][0]`. The address `&a[r][c]` follows row-major order; programs can use it directly without manual byte-pointer arithmetic.

```c
#include <stdio.h>
#include <stddef.h>

int main(void) {
    int a[3][4] = {
        { 1,  2,  3,  4},
        { 5,  6,  7,  8},
        { 9, 10, 11, 12}
    };

    size_t r = 1, c = 2;
    size_t cols = sizeof a[0] / sizeof a[0][0];
    size_t ordinal = r * cols + c;
    size_t offset_bytes = ordinal * sizeof a[0][0];

    printf("a[%zu][%zu] = %d\n", r, c, a[r][c]);
    printf("Memory ordinal: %zu\n", ordinal);
    printf("Offset: %zu bytes\n", offset_bytes);
    printf("Element address: %p\n", (void *)&a[r][c]);

    /* Access via pointer to a ROW of 4 elements. */
    int (*rows)[4] = a;
    printf("Value via rows: %d\n", rows[r][c]);
    return 0;
}
```

`int (*rows)[4]` is a pointer to a row of 4 integers; it is completely different from `int **`. The two cannot be used interchangeably to arbitrarily represent a C `int[3][4]` array.

## 6. Two-Dimensional Arrays: Column-Major Layout

In **column-major** order, all elements of column `0` are stored first, followed by column `1`, and then the remaining columns:

```text
A has 3 rows × 4 columns (column-major)

Linear storage order:
A[0,0], A[1,0], A[2,0],
A[0,1], A[1,1], A[2,1],
A[0,2], A[1,2], A[2,2],
A[0,3], A[1,3], A[2,3]
```

To reach `A[r][c]`, we must skip `c` full columns, each having `R` elements, and then add `r` elements:

\[
\boxed{\operatorname{ADDR}_{col}(A[r][c])=B+(c\times R+r)\times w}
\]

With the same `R=3`, `C=4`, `w=4`, `B=0x2000` and element `A[1][2]`:

```text
Linear position = 2 × 3 + 1 = 7
Offset          = 7 × 4 = 28 bytes
Address         = 0x2000 + 28 = 0x201C
```

This address **differs from row-major's `0x2018`** even though the logical matrix is identical. The difference lies not in element values but in the **rule placing elements into memory**.

| Criterion | Row-major | Column-major |
| --- | --- | --- |
| Contiguous unit along fastest dimension | Columns within the same row | Rows within the same column |
| Linear position of `A[r][c]` | `r × C + c` | `c × R + r` |
| Incrementing `c` by 1 | Advances `w` bytes | Advances `R × w` bytes |
| Incrementing `r` by 1 | Advances `C × w` bytes | Advances `w` bytes |
| Common examples | Multidimensional arrays in C | Fortran arrays; some numerical library configurations |

The formulas above describe **contiguous arrays of equal-size elements** with 0-based lower bounds. Do not assume any arbitrary language or library always uses one fixed order: check the storage convention of the specific object.

### When Rows and Columns Have Non-Zero Lower Bounds

Suppose rows start at `L_r`, columns start at `L_c`, there are `R` rows and `C` columns, and `B = ADDR(A[L_r][L_c])`. Then:

\[
\operatorname{ADDR}_{row}(A[r][c])
= B + \big((r-L_r)\times C+(c-L_c)\big)\times w
\]

\[
\operatorname{ADDR}_{col}(A[r][c])
= B + \big((c-L_c)\times R+(r-L_r)\big)\times w
\]

Subtracting the lower bound must be done for **both indices**. Even a single lower-bound mismatch will cause the computed address to land on a different element.

## 7. Three-Dimensional and General Multidimensional Arrays

For an array `A[D][R][C]` with three dimensions in **depth – row – column** order, stored contiguously in row-major order, element `A[d][r][c]` has linear position:

\[
k = d\times (R\times C)+r\times C+c
\]

Hence:

\[
\boxed{\operatorname{ADDR}(A[d][r][c])=B+\big((d\times R+r)\times C+c\big)\times w}
\]

Example: `2 × 3 × 4` array, `w = 2` bytes. `A[1][2][3]` has position `1×12 + 2×4 + 3 = 23`, so it is `46` bytes past `A[0][0][0]`. This is the last element of the total `2×3×4 = 24` elements.

In column-major with the same dimension order `D, R, C`, the first dimension varies fastest:

\[
\operatorname{ADDR}_{col}(A[d][r][c])
=B+\big(d+D\times(r+R\times c)\big)\times w
\]

### General Row-Major Formula for `k` Dimensions

With dimension sizes `n_0, n_1, ..., n_{k-1}` and 0-based indices `i_0, i_1, ..., i_{k-1}`, the linear position is:

\[
\operatorname{index} = \sum_{j=0}^{k-1}
\left(i_j \prod_{t=j+1}^{k-1}n_t\right)
\]

The empty product for the last dimension is taken as `1`. The byte address is `B + index × w`. For non-zero lower bounds, replace each `i_j` with `i_j - L_j`.

In practice, instead of writing a long summation formula, we often use **Horner's form** to linearize indices and reduce errors:

```text
3D array [D][R][C]:
index = ((d * R) + r) * C + c

4D array [A][B][C][D]:
index = (((i * B) + j) * C + k) * D + l
```

The key point is that the dimension **varying fastest in memory** has the smallest step.

## 8. Stride: A More General Model Than Multiplying by `w`

**Stride** is the number of bytes by which the address changes when one index increases by `1` while the other indices remain fixed. For a 2D array, let `s_r` be the row stride and `s_c` be the column stride:

\[
\boxed{\operatorname{ADDR}(A[r][c])=B+r\times s_r+c\times s_c}
\]

This is a **byte-unit** formula assuming `B` points to logical element `A[0][0]`. For standard contiguous storage:

| Layout | `s_r` | `s_c` |
| --- | --- | --- |
| Row-major, `C` columns | `C × w` | `w` |
| Column-major, `R` rows | `w` | `R × w` |

### Example with End-of-Row Padding (Row Pitch)

Suppose each logical row has `3` pixels, each pixel is `4` bytes, yet an imaging system requires **each physical row to be 16 bytes long** due to padding:

```text
Row 0: [p00:4 B][p01:4 B][p02:4 B][pad:4 B]
Row 1: [p10:4 B][p11:4 B][p12:4 B][pad:4 B]
                                  total 16 B/row
```

Here `s_r = 16`, `s_c = 4`. With `B=0x3000`, the address of pixel `A[1][2]`:

```text
ADDR(A[1][2]) = 0x3000 + 1×16 + 2×4
              = 0x3000 + 24
              = 0x3018
```

Using the unpadded row-major formula `B + (1×3+2)×4` would yield `0x3014`, **off by 4 bytes**. Therefore, for images, tensors, device memory, or padded data structures, use the **actual stride** provided by the API.

**Distinction to keep in mind:** a C array declared `int a[R][C]` has consecutive subarray rows with `sizeof a[0] = C × sizeof a[0][0]`; padding between rows in the image example arises from a **specific format or API representation**, not because C secretly inserts padding rows into ordinary arrays.

### Views, Slices, and Steps Greater Than 1

A *view* can reference original data without copying. For example, selecting every second column in a 6-column row-major matrix with `w=4` bytes:

```text
Original matrix (row stride 24 B, column stride 4 B)
Select original columns: 0, 2, 4

New view has:
  row stride    = 24 bytes
  column stride = 8 bytes
```

The view's elements are not contiguous even though they can be accessed with two-index syntax. Some systems also support negative strides for reverse traversal; in that case the view's base address must be adjusted appropriately so every valid access stays within the allocated data region.

**Not every slice is contiguous**, and not every tensor supporting `A[r][c]` indexing has address `B+(r×C+c)×w`.

## 9. Element Size, Alignment, and Indirect Representations

### Fixed-Size Elements Do Not Necessarily Equal the Sum of Field Sizes

In a C array of `struct`s, elements are also stored adjacently. However, a `struct` may contain **padding bytes** to satisfy field alignment and alignment of the next element.

```c
#include <stddef.h>

struct Record {
    char tag;
    int value;
};

struct Record data[10];

/* The byte distance between data[i] and data[i+1]
   is sizeof(struct Record), which can exceed
   sizeof(char) + sizeof(int). */

/* offsetof(struct Record, value) gives the offset of the value field. */
```

Hence, the right formula for an array of records is:

\[
\operatorname{ADDR}(data[i])=B+i\times\operatorname{sizeof}(\texttt{struct Record})
\]

And the address of field `value` in the `i`-th record is the record's address plus `offsetof(struct Record, value)` bytes. Never guess padding or alignment from one machine and apply it to all platforms.

### Pointer Arrays and Object Arrays

```c
int values[3] = {10, 20, 30};  /* three adjacent int values */
int *ptrs[3];                  /* three adjacent pointers */
```

For `values`, `w = sizeof(int)`; for `ptrs`, `w = sizeof(int *)`. The fact that `ptrs[i]` is adjacent to `ptrs[i+1]` **says nothing** about the locations of `*ptrs[i]` and `*ptrs[i+1]`. The pointers may point to completely different objects, or be uninitialized if not yet assigned.

Similarly, Python's `list` stores a sequence of **object references**. Indexed element access still typically takes `O(1)` time, yet Python objects are not required to sit contiguously like integers in a C array. Even more so, a list of strings of varying lengths cannot compute character addresses across all strings using a single fixed `w`.

### Variable-Length Values

A byte region holding variable-length records can still be contiguous, yet if record `i` is `w_i` bytes long, the starting address of the `k`-th record is:

\[
B+\sum_{i=0}^{k-1}w_i
\]

That sum cannot be replaced by `k×w` without a common size `w`. To access an arbitrary record quickly, systems typically store an **offset table** or auxiliary index. This example shows that contiguous byte layout alone is **not enough** to guarantee `O(1)` random access if element positions cannot be computed by a fixed formula.

## 10. How Does the Address Formula Relate to Complexity?

For an array storing fixed-size elements, retrieving `A[i]` requires only a finite number of additions/multiplications or address computations, **without following `i` preceding elements**. In the RAM model with sufficiently large machine words and constant-cost address arithmetic, indexed access is `O(1)`.

However, three questions should be separated:

| Question | Conclusion |
| --- | --- |
| How many operations in terms of `n` are needed to compute the offset of `A[i]`? | `O(1)` for fixed-size elements and fixed dimension count. |
| How long does reading the bytes at that address take on a real CPU? | Depends on cache hit/miss, TLB, main memory, contention, and many hardware factors. |
| Is inserting an element into the middle `O(1)` just because its address can be computed? | No. Subsequent elements usually must be shifted, taking `O(n)` worst-case time. |

### Memory Locality

When traversing `A[0]`, `A[1]`, `A[2]`, ... on an array storing values directly, addresses are adjacent. The CPU can use multiple elements within the same **cache line** and prefetch upcoming data, making sequential traversal typically efficient.

For a row-major matrix, iterating columns in the inner loop is usually favorable:

```c
for (size_t r = 0; r < R; ++r) {
    for (size_t c = 0; c < C; ++c) {
        use(a[r][c]);  /* Columns are adjacent within a row. */
    }
}
```

Reversing the loops to column-outer, row-inner makes the stride between consecutive accesses typically `C × w` bytes, which can reduce locality. Both traversals still read `R×C` elements (`Θ(RC)`), yet real runtime can differ. Here `use` is an illustrative function, not a built-in C function; it must be defined when compiling the snippet in a program.

### Dynamic Arrays Can Change Their Base Address

A dynamic array commonly maintains two counts: `size` (currently used elements) and `capacity` (elements it can hold before expanding). When `size` reaches `capacity`, an insertion may allocate a larger region and copy the data, causing **the base address `B` to change**. The formula `B + i×w` remains valid within the **current array region**, but old addresses must not be used once the old region is invalidated.

For example, in C, a successful `realloc` renders the old pointer invalid for further use, even if the new address value happens to look the same. In high-level languages, memory management mechanisms differ; the key point is never to infer address stability from indexed-access capability.

### Note on Virtual Addresses and Overflow Arithmetic

Addresses like `0x1000` or `0x2000` in this lesson are only model examples. User programs normally operate on **virtual addresses**; mapping to physical RAM is managed by the OS and hardware. Contiguity in virtual addresses does not imply physical RAM pages are necessarily adjacent either.

When computing `n×w` or `i×w`, **integer overflow** must be avoided. In C, with `size_t`, multiplication can wrap modulo `SIZE_MAX+1` and produce a smaller allocation size than intended; safe allocators should check bounds before multiplying. A mathematically correct formula does not replace verifying that the result fits in the program's numeric type.

## 11. Workflow for Solving Address Calculation Problems

You can follow these six steps:

1. **Identify the base address `B`:** Is it the address of the first element or another element? Is it a hypothetical address or a real one provided by a program?
2. **Identify the byte unit:** Is element size `w` or the actual type's `sizeof`? Does the problem involve padding, strides, or indirect pointers?
3. **Identify dimensions and bounds:** 1D `n`, 2D `R×C`, multidimensional `n_0×...×n_{k-1}`; where do the indices start?
4. **Identify the layout rule:** Row-major, column-major, or system-supplied strides.
5. **Compute the linear position or byte offset:** Apply the right formula, verify indices are in range, and check arithmetic does not overflow.
6. **Add to the base address and cross-check:** Check how much the address increases between adjacent elements and whether the address falls within the valid data region.

A common mistake is performing the right multiplication with the **wrong quantity**: using row count `R` instead of column count `C` in row-major order, taking the element index instead of the byte offset, or treating `B` as `A[0]` when the problem states `B` belongs to an element with a non-zero lower bound.

## 12. Self-Check Exercises

### Exercise 1 — One-Dimensional Array

Array `A` has `10` elements, `8` bytes each, `ADDR(A[0])=0x4000`. Compute `ADDR(A[7])`. Is index `10` valid for reading data?

**Answer:** Offset `7×8=56` bytes (`0x38`), so address `0x4038`. Index `10` is invalid; valid indices are `0..9`.

### Exercise 2 — Array with Non-Zero Lower Bound

Array `A[5..12]` consists of `2`-byte elements. The address of `A[5]` is `1000` (decimal). Compute the address of `A[9]`.

**Answer:** `1000 + (9-5)×2 = 1008` (decimal).

### Exercise 3 — Row-Major and Column-Major

Matrix `A` has `4` rows, `5` columns, `4` bytes per element, `B=0x5000`. Compute the byte offset of `A[2][3]` for both layouts.

**Answer:** Row-major: `(2×5+3)×4=52` bytes. Column-major: `(3×4+2)×4=56` bytes. Corresponding addresses are `0x5034` and `0x5038`.

### Exercise 4 — Padded Row Pitch

An image has `5` pixels per row, `3` bytes per pixel, and `row_pitch = 16` bytes. `B=0x6000`. Compute the address of pixel `(r=2, c=4)`.

**Answer:** `0x6000 + 2×16 + 4×3 = 0x6000 + 44 = 0x602C`. Using `5×3=15` as row stride would give the wrong address because it ignores padding bytes.

### Exercise 5 — Pointers and Element Size

In C we have `double a[20]`. Why does `a + 3` typically not advance the address by exactly `3` bytes? When passing `a` to a function taking `double *p`, why is `sizeof p / sizeof p[0]` not the way to determine the original array's element count?

**Answer:** `a + 3` advances by **three `double` elements**, i.e., `3×sizeof(double)` bytes. Inside the function, `p` is only a pointer, so `sizeof p` is the size of a pointer, not the total bytes of array `a`; the length must be passed separately.

### Exercise 6 — Three Dimensions and Bounds

Row-major array `A[2][3][4]`, `2` bytes per element, base address `B=10000` (decimal). Compute `ADDR(A[1][1][2])`.

**Answer:** `index = (1×3+1)×4+2 = 18`, offset `18×2=36`, address `10036` (decimal). There are `24` elements in total, so index `(1,1,2)` is within valid bounds.

---

**Takeaway:** For an array of fixed-size elements stored contiguously, **address = base address + byte offset**. One-dimensional arrays use `i×w`; 2D row-major uses `(r×C+c)×w`, column-major uses `(c×R+r)×w`; the general representation uses **per-dimension strides**. Always verify index bounds, element sizes, layout rules, and valid memory regions before computing or dereferencing addresses.
