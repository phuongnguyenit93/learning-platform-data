# Multidimensional Prefix Sums

## 1. Problem: Multi-Region Sum Queries on Matrices and Data Volumes

Given a 2D array `A` with `R` rows and `C` columns, if asked once for the sum of elements in a rectangle, we can scan every cell of the target region. However, when there are thousands or millions of queries on **the same rarely changing matrix**, rescanning every cell per query is very expensive.

**Multidimensional prefix sums** preprocess the sums of rectangles, boxes, or hyperboxes starting from the origin. Using the **inclusion–exclusion principle**, the sum of any arbitrary axis-aligned region can be computed from a small number of prefix sums.

Distinctions by dimension:
- **1D:** array of length `n`, prefix stores the sum from the start of the sequence to a position. A range sum comes from two prefixes.
- **2D:** `R × C` matrix, prefix stores the sum of the rectangle from the top-left corner; a region sum comes from **four** prefix values.
- **3D:** `X × Y × Z` data volume, prefix stores the sum of the box from the origin; a box sum comes from **eight** prefix values.
- **`d`-dimensional:** axis-aligned hyperbox query region; the general formula involves **\(2^d\)** corner additions/subtractions when `d` is the number of dimensions.

Here, "sum" refers to adding numeric values; the direct method also applies to other cumulative quantities, provided subtraction can be performed to remove parts outside the query region. For instance, data could be object counts on a grid, accumulated temperature, or cell scores.

**Important usage condition:** the algorithm is optimal for static data or when queries greatly outnumber updates. When a single element changes, many prefix values may have to be recomputed; static query problems must be distinguished from dynamic update problems.

## 2. Review of One-Dimensional Prefix Sums

For an array `A` indexed `0..n−1`, define a prefix array with one padding element:

\[
P[0]=0,\qquad
P[i+1]=P[i]+A[i]\quad(0\le i<n).
\]

Consequently, \(P[t]\) is the sum of the **first `t` elements**, i.e., the half-open interval `[0, t)`.

The sum of the half-open interval `[l, r)`, with \(0\le l\le r\le n\), is:

\[
sum(l,r)=P[r]-P[l].
\]

If the problem uses a closed interval `[l, r]` and 0-based indexing, switch to \(P[r+1]-P[l]\).

The padding entry `P[0] = 0` ensures ranges starting at `0` are computed correctly and allows empty ranges `l = r` to have sum `0` without special-casing index `−1`.

## 3. Building Two-Dimensional (2D) Prefix Sums

Given a 0-indexed matrix `A` with `R` rows and `C` columns, create a prefix matrix `P` of size **(R+1) × (C+1)** with row `0` and column `0` all equal to `0`.

**Exact definition:** \(P[i][j]\) is the sum of cells in `A` spanning rows `[0, i)` and columns `[0, j)`, i.e., the first `i` rows and first `j` columns. Hence \(P[0][j]=P[i][0]=0\).

Recurrence formula for \(1\le i\le R,\ 1\le j\le C\):

\[
\boxed{P[i][j]
= A[i-1][j-1] + P[i-1][j] + P[i][j-1] - P[i-1][j-1]}
\]

**Why is this correct?** `P[i−1][j]` contains all cells above; `P[i][j−1]` contains all cells to the left. Adding the two regions counts the top-left intersection `P[i−1][j−1]` twice, so it must be subtracted once. Finally, add the new cell `A[i−1][j−1]`. This is the two-dimensional counterpart of 1D cumulative summation.

Example:

~~~text
Matrix A (3 × 3):
 1   2   3
 4   5   6
 7   8   9

Matrix P (4 × 4), with padding row and column:
 0   0   0   0
 0   1   3   6
 0   5  12  21
 0  12  27  45
~~~

For instance, \(P[2][2]=1+2+4+5=12\) and \(P[3][3]=45\), which is the sum of the entire matrix. The sum of the bottom-right rectangle `[5, 6; 8, 9]` is `28`.

**Construction cost:** there are `R·C` real cells; each cell requires only a few additions/subtractions, so time is **\(\Theta(RC)\)**. Storing the prefix table takes **\(\Theta(RC)\)** space when `R, C` are positive; aside from the output table, only a few loop variables are needed.

## 4. Querying a Rectangle Sum via Four Corners

Suppose a rectangle query has top-left corner `(r1, c1)` and bottom-right corner `(r2, c2)`, **both inclusive**, with:

\[
0\le r1\le r2<R,\qquad 0\le c1\le c2<C.
\]

Using table `P` with one padding row/column, the formula is:

\[
\boxed{
S(r1,c1,r2,c2)=
P[r2+1][c2+1]
-P[r1][c2+1]
-P[r2+1][c1]
+P[r1][c1]
}
\]

The formula can be read in four steps:

1. Take the sum from the origin to the bottom-right corner: \(P[r2+1][c2+1]\).
2. Subtract the region **above** the rectangle: \(P[r1][c2+1]\).
3. Subtract the region **to the left** of the rectangle: \(P[r2+1][c1]\).
4. Add back the top-left corner region \(P[r1][c1]\), because it was subtracted twice.

Examples on `A = 1..9`:

- Whole matrix sum: \(S(0,0,2,2)=P[3][3]=45\).
- Bottom-right `2×2` square sum: \(S(1,1,2,2)=45-6-12+1=28\).
- Single center cell: \(S(1,1,1,1)=12-3-5+1=5\).
- A single row or single column is computed by the exact same formula, with no special branches needed.

**Each query performs only four reads from `P` and a constant number of arithmetic operations:** \(\Theta(1)\) time once `P` is built. For `Q` queries on a static matrix, total cost is **\(\Theta(RC+Q)\)** plus I/O cost. Direct region scanning costs time proportional to each query's area, worst-case `O(QRC)`.

### Half-Open Indexing Form

If a query is expressed by row range `[r1, r2)` and column range `[c1, c2)` with \(0\le r1\le r2\le R\) and \(0\le c1\le c2\le C\), then:

\[
S=P[r2][c2]-P[r1][c2]-P[r2][c1]+P[r1][c1].
\]

The half-open form matches the definition of `P` directly and allows a dimension of length `0`, giving sum `0`. However, **do not mix** the half-open formula with closed-range coordinates: off-by-one errors are the most common mistake.

## 5. Extension to Three Dimensions (3D)

For a 3D array `A` of dimensions `X × Y × Z`, define table `P` of size `(X+1) × (Y+1) × (Z+1)`:

\[
P[i][j][k]
=\sum_{0\le x<i}\sum_{0\le y<j}\sum_{0\le z<k}A[x][y][z].
\]

Any face with at least one coordinate equal to `0` has sum `0`.

Construction formula from seven neighboring prefix regions and the current cell:

\[
\begin{aligned}
P[i][j][k] ={}& A[i-1][j-1][k-1]\\
&+P[i-1][j][k]+P[i][j-1][k]+P[i][j][k-1]\\
&-P[i-1][j-1][k]-P[i-1][j][k-1]-P[i][j-1][k-1]\\
&+P[i-1][j-1][k-1].
\end{aligned}
\]

Three face regions are added; three pairwise intersections are subtracted; the triple intersection is added back. The **+ − +** sign pattern reflects the inclusion–exclusion principle.

For a half-open box `[x1, x2) × [y1, y2) × [z1, z2)`, the sum is:

\[
\begin{aligned}
S={}&P[x2][y2][z2]\\
&-P[x1][y2][z2]-P[x2][y1][z2]-P[x2][y2][z1]\\
&+P[x1][y1][z2]+P[x1][y2][z1]+P[x2][y1][z1]\\
&-P[x1][y1][z1].
\end{aligned}
\]

There are **eight corners**: one corner with all upper bounds carrying `+`, three corners replacing one coordinate with its lower bound carrying `−`, three corners replacing two coordinates with their lower bounds carrying `+`, and the corner with all lower bounds carrying `−`.

Example `2×2×2` cube:

~~~text
Layer x=0:        Layer x=1:
1   2             5   6
3   4             7   8
~~~

The sum of the whole cube is \(1+2+\cdots+8=36\). The sum of just layer `x = 1` (across both `y, z`) equals \(5+6+7+8=26\). Both queries read at most eight values from `P`, without scanning the cells of the box again.

**Complexity:** 3D construction takes \(\Theta(XYZ)\) time, storing `P` takes \(\Theta(XYZ)\) space, and a box query takes \(\Theta(1)\) because the number of corners is fixed at `8`.

## 6. Complete Java 17+ Code for 2D and 3D

Create the file **MultiDimensionalPrefixSumDemo.java**. The code uses `long` for sums and a dedicated class for each dimensionality. The `sum` interface uses **closed coordinates, 0-based indexing**: both lower and upper bounds are included in the queried region.

~~~java
public final class MultiDimensionalPrefixSumDemo {
    private MultiDimensionalPrefixSumDemo() {
    }

    static final class Prefix2D {
        private final int rows;
        private final int cols;
        private final long[][] prefix;

        Prefix2D(int[][] a) {
            if (a == null || a.length == 0
                    || a[0] == null || a[0].length == 0) {
                throw new IllegalArgumentException("Matrix must be nonempty");
            }
            rows = a.length;
            cols = a[0].length;
            prefix = new long[rows + 1][cols + 1];

            for (int i = 1; i <= rows; i++) {
                if (a[i - 1] == null || a[i - 1].length != cols) {
                    throw new IllegalArgumentException("Ragged matrix");
                }
                for (int j = 1; j <= cols; j++) {
                    prefix[i][j] = a[i - 1][j - 1]
                            + prefix[i - 1][j]
                            + prefix[i][j - 1]
                            - prefix[i - 1][j - 1];
                }
            }
        }

        long sum(int top, int left, int bottom, int right) {
            if (top < 0 || left < 0
                    || bottom < top || right < left
                    || bottom >= rows || right >= cols) {
                throw new IllegalArgumentException("Invalid 2D rectangle");
            }
            return prefix[bottom + 1][right + 1]
                    - prefix[top][right + 1]
                    - prefix[bottom + 1][left]
                    + prefix[top][left];
        }
    }

    static final class Prefix3D {
        private final int xSize;
        private final int ySize;
        private final int zSize;
        private final long[][][] prefix;

        Prefix3D(int[][][] a) {
            if (a == null || a.length == 0
                    || a[0] == null || a[0].length == 0
                    || a[0][0] == null || a[0][0].length == 0) {
                throw new IllegalArgumentException("Volume must be nonempty");
            }

            xSize = a.length;
            ySize = a[0].length;
            zSize = a[0][0].length;

            for (int x = 0; x < xSize; x++) {
                if (a[x] == null || a[x].length != ySize) {
                    throw new IllegalArgumentException("Ragged volume");
                }
                for (int y = 0; y < ySize; y++) {
                    if (a[x][y] == null || a[x][y].length != zSize) {
                        throw new IllegalArgumentException("Ragged volume");
                    }
                }
            }

            prefix = new long[xSize + 1][ySize + 1][zSize + 1];
            for (int x = 1; x <= xSize; x++) {
                for (int y = 1; y <= ySize; y++) {
                    for (int z = 1; z <= zSize; z++) {
                        prefix[x][y][z] = a[x - 1][y - 1][z - 1]
                                + prefix[x - 1][y][z]
                                + prefix[x][y - 1][z]
                                + prefix[x][y][z - 1]
                                - prefix[x - 1][y - 1][z]
                                - prefix[x - 1][y][z - 1]
                                - prefix[x][y - 1][z - 1]
                                + prefix[x - 1][y - 1][z - 1];
                    }
                }
            }
        }

        long sum(int x1, int y1, int z1,
                 int x2, int y2, int z2) {
            if (x1 < 0 || y1 < 0 || z1 < 0
                    || x2 < x1 || y2 < y1 || z2 < z1
                    || x2 >= xSize || y2 >= ySize || z2 >= zSize) {
                throw new IllegalArgumentException("Invalid 3D box");
            }

            int xa = x1, xb = x2 + 1;
            int ya = y1, yb = y2 + 1;
            int za = z1, zb = z2 + 1;

            return prefix[xb][yb][zb]
                    - prefix[xa][yb][zb]
                    - prefix[xb][ya][zb]
                    - prefix[xb][yb][za]
                    + prefix[xa][ya][zb]
                    + prefix[xa][yb][za]
                    + prefix[xb][ya][za]
                    - prefix[xa][ya][za];
        }
    }

    public static void main(String[] args) {
        int[][] matrix = {
            {1, 2, 3},
            {4, 5, 6},
            {7, 8, 9}
        };
        Prefix2D p2 = new Prefix2D(matrix);
        System.out.println("2D whole = " + p2.sum(0, 0, 2, 2));
        System.out.println("2D lower-right = " + p2.sum(1, 1, 2, 2));
        System.out.println("2D center = " + p2.sum(1, 1, 1, 1));

        int[][][] cube = {
            {
                {1, 2},
                {3, 4}
            },
            {
                {5, 6},
                {7, 8}
            }
        };
        Prefix3D p3 = new Prefix3D(cube);
        System.out.println("3D whole = " + p3.sum(0, 0, 0, 1, 1, 1));
        System.out.println("3D second layer = " + p3.sum(1, 0, 0, 1, 1, 1));
    }
}
~~~

Compile and run:

~~~bash
javac MultiDimensionalPrefixSumDemo.java
java MultiDimensionalPrefixSumDemo
~~~

Stdout output:

~~~text
2D whole = 45
2D lower-right = 28
2D center = 5
3D whole = 36
3D second layer = 26
~~~

Code explanation:
- **Prefix2D** creates the padding row/column and computes each cell from the row above, column to the left, and intersection region. `sum` uses the four-corner formula.
- **Prefix3D** verifies the input volume is a rectangular 3D box (no uneven layers/rows), applies the formula with seven neighboring prefixes and one data cell. `sum` uses the eight-corner formula.
- `main` tests querying the whole domain, a sub-region, a single 2D cell, and a 3D layer. Integer addition is widened to `long` because the `prefix` operands are `long`; note that sums exceeding the `long` range will still overflow.
- Both `sum` methods accept only **non-empty regions** expressed in closed coordinates. Empty regions can be supported by a separate half-open interface if a problem needs them; do not silently reinterpret `bottom < top` calls as empty.

The code illustrates static data; after building table `P`, modifying elements in `matrix` or `cube` **does not automatically update** `P`.

## 7. `d`-Dimensional Formula and Inclusion–Exclusion

In `d` dimensions, each coordinate along axis `t` lies in `[0, n_t)`. We use the prefix table:

\[
P(b_1,\ldots,b_d)
=\sum_{0\le i_1<b_1}\cdots\sum_{0\le i_d<b_d}
 A(i_1,\ldots,i_d).
\]

Half-open hyperbox query:

\[
[l_1,r_1)\times\cdots\times[l_d,r_d).
\]

For each binary vector \(\varepsilon\in\{0,1\}^d\), choose corner coordinate \(t_j=l_j\) when \(\varepsilon_j=1\), and \(t_j=r_j\) when \(\varepsilon_j=0\). Then:

\[
\boxed{
S=\sum_{\varepsilon\in\{0,1\}^{d}}
(-1)^{\varepsilon_1+\cdots+\varepsilon_d}
P(t_1,\ldots,t_d)
}
\]

Interpretation: start with the prefix region whose coordinates are all upper bounds, subtract the regions below the lower limit along each single axis, add back pairwise axis intersections, and continue alternating signs according to the number of axes set to their lower bound. There are exactly **\(2^d\) corner combinations**.

- For `d = 1`, there are `2` corners, matching the 1D prefix formula.
- For `d = 2`, there are `4` corners, matching the rectangle formula.
- For `d = 3`, there are `8` corners, matching the box formula.

If `d` is a small constant, one query uses O(1) operations relative to the sizes along each dimension; if `d` is treated as an input variable, query cost is **O(\(2^d\))**. Let \(N=\prod_{j=1}^{d}n_j\) be the number of elements in the volume. The prefix table has \(\prod(n_j+1)\) cells; it can be built by **performing `d` sequential cumulative passes, one along each axis**, taking O(`d·N`) work for the non-padding region, or using direct inclusion–exclusion recurrence with O(\(2^d\)) terms per cell. Memory scales with the number of stored prefix cells and can grow very large as dimensionality increases.

## 8. Complexity, Data Updates, and Choosing a Structure

| Method | Preprocessing | 2D sum query | Point update |
|---|---|---|---|
| Scan each rectangle | O(1) beyond input data | O(region area) | O(1) |
| 2D prefix sum table | \(\Theta(RC)\) | \(\Theta(1)\) | May affect \(\Theta(RC)\) prefix values |
| 2D Fenwick Tree (BIT) | Depends on construction; O(`RC log R log C`) via point updates | O(`log R log C`) | O(`log R log C`) |
| 2D Segment Tree | Implementation-dependent | Typically O(`log R log C`) | Typically O(`log R log C`) |

**Why are point updates hard with a prefix table?** Changing `A[r][c]` by \(\Delta\) increases every `P[i][j]` with \(i>r\) and \(j>c\) by \(\Delta\). The number of affected cells is `(R − r)(C − c)`, which is `RC` in the worst case. If updates and queries interleave continuously, a 2D Fenwick tree or an appropriate dynamic structure is usually better.

**Distinction from multidimensional difference arrays:** when the requirement is "add \(\Delta\) to many rectangles, and only output the final matrix at the end," a 2D difference array can record each region update at four corners and then take prefix sums to recover values. This is a **batch range-update problem**, distinct from "computing region sums repeatedly on a static matrix." Do not swap one structure for the other without checking the query type and update timing.

**Choosing numeric types:** if `A` holds `int` values, the sum of many cells can exceed the `int` range; `long` reduces the risk but does not guarantee immunity. When huge values require exact answers, consider overflow checking or larger integer types. Floating-point numbers can accumulate rounding errors depending on addition/subtraction order; use suitable tolerances in tests if using `double`.

## 9. Common Mistakes and Test Cases

1. **Mixing 0-based and 1-based indexing:** `P` is padded by one zero row/column/face. Querying closed coordinates `[r1..r2]` must use `r2 + 1` in `P`.
2. **Forgetting to add back the intersection:** in 2D, after subtracting top and left, the intersection is subtracted twice; `P[r1][c1]` must be added back.
3. **Missing one of the eight 3D corners or getting signs wrong:** three single-lower-bound corners take `−`, three two-lower-bound corners take `+`, and the three-lower-bound corner takes `−`.
4. **Omitting padding rows/columns:** queries touching the top or left border lead to negative indices or excessive special cases. Use `P` of size `R + 1` by `C + 1`.
5. **Testing only positive numbers:** the formulas still hold for negative numbers and zeros; include mixed negative/positive tests to expose sign errors.
6. **Assuming `P` updates when `A` is modified:** a prefix table is preprocessed data; it must be rebuilt or replaced by a dynamic structure.
7. **Forgetting memory grows as the product of dimensions:** 3D and `d`-D volumes can exceed memory limits even when each individual dimension seems modest.
8. **Using `int` for large sums:** silent overflow can occur; consider `long` or arbitrary-precision integers.
9. **Accepting ragged matrices:** explicitly enforce rectangular dimensions; Java jagged arrays must be validated before building `P`.
10. **Claiming O(1) when `d` varies:** O(1) holds only for fixed dimensionality; in general, \(2^d\) corners are needed.
11. **Leaving empty regions undefined:** half-open formulas yield `0` when any dimension has length `0`; APIs using closed coordinates should specify whether empty inputs are errors or return `0`.
12. **Confusing region sums with region maxima:** inclusion–exclusion addition/subtraction does not carry over to `max`/`min`; different structures and reasoning are needed.

Recommended test cases:
- `1×1` matrix; whole-domain query, single cell, border rows/columns, top-left and bottom-right corners.
- Matrix with negative numbers and zeros; overlapping region sums; many repeated queries on the same table.
- `1×1×1` and `2×2×2` 3D volumes; querying a single layer, a single line, a single cell, and the entire cube.
- Out-of-bounds or inverted coordinates, empty matrices, and uneven row lengths per the API contract.

**Cross-check testing:** for small matrices, write a direct loop over the cells in each region and compare with the prefix table sum for all valid rectangles. For small 3D volumes, do the same with triple nested loops over all boxes. This is especially effective at catching sign and off-by-one errors.

## 10. Self-Check

**Question 1.** Given `A = [[1,2,3],[4,5,6],[7,8,9]]`, what is the sum of the region with corners `(1, 1)` and `(2, 2)`?  
**Answer:** \(5+6+8+9=28\). From table `P`: \(45-6-12+1=28\).

**Question 2.** Why is table `P` created one row and one column larger than `A`?  
**Answer:** To represent empty prefixes as `0`, allowing queries touching the top/left edges without referencing negative indices.

**Question 3.** How many corners must a 3D prefix table read to compute any box sum?  
**Answer:** Eight corners by inclusion–exclusion. In `d` dimensions, there are \(2^d\) corners.

**Question 4.** After building `P`, if we add `10` to `A[0][0]`, is querying the old `P` still correct?  
**Answer:** No. Every prefix containing that cell must be increased by `10`; with a static table, it must be updated or rebuilt before querying.

**Question 5.** If each dimension has size `n` and dimensionality `d` is a variable, approximately how many cells does the prefix table need?  
**Answer:** \((n+1)^d\) cells with padding, and a general box query uses \(2^d\) corner combinations. This is why dimensionality and memory must be considered upfront at design time.

**Key takeaway:** multidimensional prefix sums **trade preprocessing and memory for fast region sum queries**. Keep half-open or closed coordinates consistent, use zero-padded faces, and apply inclusion–exclusion with signs determined by the number of lower-bound coordinates selected.
