# Searching in Ordered Matrices

Searching for a value in a matrix can be as simple as checking every cell, yet **when the matrix has a guaranteed ordering property**, we can eliminate many cells without reading them. The hardest part is not writing the loop, but understanding precisely **how the matrix is sorted**. The three statements "each row is sorted", "each row and each column are sorted", and "the whole matrix is sorted in row-major order" are **not equivalent**; applying an algorithm designed for a stronger structure when a problem guarantees only a weaker one leads to wrong answers.

This lesson covers search strategies matching each ordering form, invariants proving correctness, complexity in terms of rows and columns, edge cases, duplicates, and a standalone Java 17+ example.

**Learning objectives:** identify the exact ordering structure from specifications and counterexamples; choose full scan, per-row binary search, corner staircase search, or virtual-index binary search; understand when results give only "any valid position" versus when the first position can be found; avoid flattened binary search on matrices sorted only by row and column.

## 1. Problem, indexing, and input contract

Given a rectangular matrix with `m` rows and `n` columns, where each cell holds an integer `a[r][c]` using **0-based** indexing:

- `0 ≤ r < m` is the row index.
- `0 ≤ c < n` is the column index.
- The basic goal is determining whether `target` appears in the matrix; if present, return **a valid coordinate pair** `(r,c)`, otherwise return `(-1,-1)`.
- Requiring the **first coordinate in row-major order** means picking the pair with smallest `r`, and within that row the smallest `c`. That is a different goal from "any valid position", especially with duplicates.

A **rectangular** matrix means all rows exist, are non-null, and share the same column count. A Java 2D array `int[][]` can be a **jagged array** (rows of differing lengths), so algorithms using `n = a[0].length` and assuming uniform row lengths require the rectangular precondition. An empty matrix—having 0 rows or 0 columns—contains no elements.

Without any ordering guarantee, the right method is inspecting all cells top-to-bottom, left-to-right and stopping when found. The worst case inspects `m·n` cells, i.e., **Θ(mn)** time and O(1) auxiliary space; it finishes early only when the element happens to sit near the start.

**Choose the algorithm by reading the preconditions:** never assume a matrix is sorted merely because rows look ascending in a few examples. Correctness must hold for **all inputs permitted by the problem statement**.

## 2. Three ordered matrix forms

### 2.1. Only each row is sorted

For every row `r` and adjacent columns:

`a[r][c] ≤ a[r][c+1]`.

No assumption is made about ordering between two rows or between two cells in the same column across rows. Example:

~~~text
 1   4   9  13
 2   3   8  11
-5   0   7  20
~~~

Each row is nondecreasing. Yet the first column is `1,2,-5`, not ascending, and reading row by row gives `1,4,9,13,2,3,...`, also not ascending.

**Valid strategy:** binary search each row individually, or scan each row. With `m` rows of `n` elements each, per-row binary search takes **O(m log(n+1))** worst-case time and O(1) auxiliary space when written iteratively. You can skip a row when `target < a[r][0]` or `target > a[r][n-1]`, since all values in that row fall between those two endpoints; that exclusion **applies only to that individual row**.

### 2.2. Each row and each column are sorted nondecreasingly

In addition to nondecreasing rows, the following holds:

`a[r][c] ≤ a[r+1][c]` for all valid indices.

Example 5×5 matrix:

~~~text
 1   4   7  11  15
 2   5   8  12  19
 3   6   9  16  22
10  13  14  17  24
18  21  23  26  30
~~~

Each row increases left to right, and each column increases top to bottom. However, **the entire sequence in row-major order is not ascending**: the end of row 0 (`15`) exceeds the start of row 1 (`2`).

**Signature strategy:** start at the **top-right corner** and eliminate one row or one column at each step, called *staircase search*. Worst-case time is **O(m+n)** with O(1) auxiliary space. The matrix does not need distinct values; `≤` allows duplicates.

### 2.3. All elements increase in row-major order (row-major sorted)

The matrix satisfies both conditions:

1. Each row is sorted nondecreasingly.
2. For adjacent rows: `a[r][n−1] ≤ a[r+1][0]`.

Example:

~~~text
 1   3   5   7
10  11  16  20
23  30  34  60
~~~

Reading left to right, row after row, yields:

`[1,3,5,7,10,11,16,20,23,30,34,60]`,

which is a nondecreasing sequence. Thus we can view the matrix as **a virtual sorted 1D array of `m·n` elements** and binary search it without copying data. Time is **O(log(mn))** and auxiliary space is O(1) in the RAM model.

This property implies each row and each column are nondecreasing, though the converse is **false**.

### 2.4. Quick decision table

| Guarantee stated in the problem | Valid algorithm | Worst-case time to find one value |
|---|---|---|
| No ordering | Scan all cells | O(mn) |
| Only each row nondecreasing | Binary search per row | O(m log(n+1)) |
| Both rows and columns nondecreasing | Search from top-right or bottom-left corner | O(m+n) |
| Each row nondecreasing **and** end of each row ≤ start of next row | Binary search on virtual row-major index | O(log(mn)) |

These bounds count `int` comparisons and accesses at O(1) cost. For `m,n>0`, binary search costs O(log(mn)); to cover the single-element case too, write O(log(mn+1)). Do not fold sortedness verification into the algorithm's complexity if the **problem already grants** the ordering invariant. If you must sort or validate every cell yourself, add preprocessing cost separately.

## 3. Per-row binary search

Suppose only each row is known to be sorted. Avoid "whole-matrix" binary search because cross-row ordering is not guaranteed.

For each row `r = 0..m−1`:

1. If the row is empty, skip it; in a rectangular matrix with `n=0`, every row is empty.
2. If `target` is smaller than the first element or larger than the last element, that entire row cannot hold `target`, so skip it.
3. Binary search within the row's index span for the first position with value `≥ target` (*lower bound*).
4. If the returned position lies within the row and equals `target`, return the coordinates; otherwise move to the next row.

0-based lower bound algorithm for one row:

~~~java
// Illustrative method; must be placed in a Java class to run standalone.
static int lowerBound(int[] row, int target) {
    int low = 0;
    int high = row.length; // [low, high)
    while (low < high) {
        int mid = low + (high - low) / 2;
        if (row[mid] < target) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low; // First index >= target; may equal row.length.
}
~~~

**Invariant:** at each step, all indices below `low` have values smaller than `target`, and all indices from `high` onward (if any) are at least `target`. When `low==high`, that is the first position not smaller than `target`. Checking `row[low]==target` afterward is mandatory: lower bound can point to a value **greater than** `target` or to `row.length`.

Scanning rows in ascending order and using lower bound returns **the first occurrence coordinate in row-major order**, even when only individual rows are sorted. Thus it also handles duplicate values cleanly.

**Cost:** suppose there are `m` rows of `n` elements each with `n≥1`. Each row uses O(1) boundary checks and O(log(n+1)) for lower bound; total O(m log(n+1)) time and O(1) auxiliary space. If `n=0`, simply handle empty structure. If row lengths vary, per-row search still works using each row's own length, though the index contract and per-row cost must be defined individually; algorithms in later sections require rectangular matrices.

**Example:** on the row-sorted matrix in `2.1` and target `7`: the first two rows do not contain 7; the third row `[-5,0,7,20]` has 7 at column 2, returning `(2,2)`. Target `11` appears at `(1,3)`.

## 4. Staircase search on a matrix with nondecreasing rows and columns

This is the key algorithm when a problem guarantees **both dimensions** are sorted without guaranteeing **global row-major order**.

### 4.1. Starting from the top-right corner

Set:

`r=0, c=n−1`.

While `(r,c)` remains inside the matrix:

- If `a[r][c] == target`: found, return `(r,c)`.
- If `a[r][c] > target`: since column `c` is nondecreasing top to bottom, **all cells below in column `c`** are ≥ `a[r][c]` > target. The entire **column `c` of the active region** can be eliminated, so decrement `c` by one.
- If `a[r][c] < target`: since row `r` is nondecreasing left to right, **all cells to the left in row `r`** are ≤ `a[r][c]` < target. The entire **row `r` of the active region** can be eliminated, so increment `r` by one.

Conceptual code:

~~~java
// Illustrative snippet; precondition:
// a is rectangular, both rows and columns are nondecreasing.
int r = 0;
int c = columns - 1;
while (r < rows && c >= 0) {
    int value = a[r][c];
    if (value == target) {
        return new Cell(r, c);
    }
    if (value > target) {
        c--;
    } else {
        r++;
    }
}
return new Cell(-1, -1);
~~~

This snippet must be placed inside a Java method where `rows`, `columns`, `a`, `target`, and `Cell` are declared; the complete runnable program is in Section `7`.

### 4.2. Tracing the path

Using the 5×5 matrix in `2.2` and `target=5`:

1. `(0,4)=15 > 5` ⇒ drop column 4 from active region, move left.
2. `(0,3)=11 > 5` ⇒ drop column 3, move left.
3. `(0,2)=7 > 5` ⇒ drop column 2, move left.
4. `(0,1)=4 < 5` ⇒ drop row 0 from active region, move down.
5. `(1,1)=5` ⇒ found.

The path is `(0,4)→(0,3)→(0,2)→(0,1)→(1,1)`. We checked only **5 cells**, instead of up to 25 in a full scan.

With `target=20`, the matrix does not contain 20. The path reads `15,19,22,16,17,26,23,21,18`, then steps past the bottom of the matrix and returns "not found". Every unvisited cell was eliminated by the ordering invariant.

### 4.3. Proving correctness via the candidate rectangle

Initially, the region potentially containing `target` is the entire matrix. During execution, maintain the invariant:

**If `target` still exists among uneliminated cells, it lies inside the rectangle spanning rows `r..m−1` and columns `0..c`.**

- **Base case:** at `r=0, c=n−1`, the candidate region is the entire matrix.
- **If `value > target`:** elements in column `c` from row `r` downward are all ≥ value; none can equal `target`. Dropping column `c` via `c--` preserves every possible solution in the remaining region.
- **If `value < target`:** elements in row `r` across columns `0..c` are all ≤ value; none can equal `target`. Dropping row `r` via `r++` preserves every possible solution in the remaining region.
- **If equal:** the current coordinates are a valid answer.
- **If `r==m` or `c<0`:** the candidate rectangle is empty. By the invariant, `target` appears nowhere viable; returning not found is right.

The argument uses both **row order** and **column order**, not visual shape or "looking close" to `target`.

### 4.4. Why O(m+n) and not O(mn)?

On every non-matching comparison, the algorithm does **one** of two things: increment `r` or decrement `c`. `r` can only increase from 0 to `m`; `c` can only decrease from `n−1` to `-1`. Since there is no backtracking, the algorithm visits at most `m+n−1` cells when `m,n≥1`, so time is O(m+n) and auxiliary space is O(1).

There exist matrices and targets forcing path length proportional to `m+n`; thus Θ(m+n) worst-case bound is tight for this strategy. Still, a specific query can terminate on the very first cell, so not every call takes `m+n` steps.

**Symmetric alternative:** start at the **bottom-left** corner `(m−1,0)`. If `value > target`, move **up** since cells to the right in that row are ≥ value; if `value < target`, move **right** since cells above in that column are ≤ value. The top-left and bottom-right corners do not yield two clean elimination moves via this simple rule; the choice of corner is part of the proof.

## 5. Binary search on a globally row-major sorted matrix

If the **entire** matrix is sorted in row-major order (not just rows and columns individually), we can map a linear index `k` to coordinates:

- `r = k / n`, integer quotient.
- `c = k % n`, integer remainder.
- `0 ≤ k < m·n`.

Then the `k`-th value in the virtual sequence is `a[k/n][k%n]`. No 1D copy is needed, keeping auxiliary space at O(1).

For example, the 3×4 matrix in `2.3` has `m·n=12`. Index `k=6` maps to `r=6/4=1`, `c=6%4=2`, holding `a[1][2]=16`.

### 5.1. Using lower bound to handle duplicates

Set the half-open search interval `[low,high)=[0,mn)`. In each iteration:

1. `mid=low+(high−low)/2`.
2. Read `value=a[mid/n][mid%n]`.
3. If `value < target`, all elements before or at `mid` are less than `target`; set `low=mid+1`.
4. Otherwise set `high=mid`, because the first index with value `≥ target` could be `mid` or to its left.

When `low==high`, `low` is the first index with value **≥ target** if one exists. Return the coordinates only if `low<mn` and the value at `low` actually **equals target**; otherwise return `(-1,-1)`.

This technique finds not merely "an arbitrary cell", but the exact **first cell in row-major order** when multiple cells hold `target`. Example:

~~~text
1  2  2
2  2  4
~~~

For target 2, lower bound on the virtual sequence `[1,2,2,2,2,4]` returns `k=1`, corresponding to `(0,1)`. Conversely, staircase search from the top-right corner hits `(0,2)` first: both are valid answers if the problem asks for **any position**, yet they are not equivalent if **first row-major position** is required.

### 5.2. Invariant and correctness

For a **nondecreasing** virtual sequence, the lower-bound invariant is:

- Every index `k < low` has value smaller than `target`.
- Every index `k ≥ high` has value greater than or equal to `target`.

Initialization `low=0, high=mn` trivially satisfies empty excluded sides. Updating `low` or `high` preserves the invariant thanks to **ascending order of the entire virtual sequence**, not just individual rows. When both bounds meet, that is the transition point from `< target` to `≥ target`. Checking equality determines whether `target` exists.

**Why is the cross-row condition needed?** Consider a matrix with only nondecreasing rows and columns:

~~~text
1  4  7
2  5  8
3  6  9
~~~

Its row-major sequence is `[1,4,7,2,5,8,3,6,9]`, which is not ascending because of drops `7→2` and `8→3`. Global binary search loses its invariant; it can skip existing values and report a false negative. This matrix is **valid for staircase search**, yet **invalid for virtual-index binary search**.

### 5.3. Integer overflow when computing virtual indices

Avoid `int total = rows * cols` when the product can exceed `int` range. In Java, multiplying two `int`s evaluates in `int` before assignment, even when the target variable is `long`:

~~~java
long unsafe = rows * cols;      // Can overflow int before assignment.
long safe = (long) rows * cols; // Cast before multiplying.
~~~

Use `long low, high, mid` and compute `mid = low + (high-low)/2` to avoid adding two large indices directly. When `mid < (long)rows*cols` and `cols>0`, division/modulo recover valid row/column indices; casting both results back to `int` is safe for Java array indexing.

Cost in the RAM model with fixed-width `long` operations: **O(log(mn))** time and O(1) auxiliary space when row-major sortedness is guaranteed. **Never** allocate a flattened `int[m*n]` array; physically flattening via copying costs O(mn) time and extra space.

## 6. Algorithm selection and proper analysis

### 6.1. Two-dimensional complexity

Matrix dimensions should usually be stated with **two parameters `m` and `n`**, not just "N". For example:

- **Full scan:** O(mn).
- **Per-row binary search:** O(m log(n+1)).
- **Staircase:** O(m+n).
- **Global row-major binary search:** O(log(mn+1)).

If `m=1` and `n` is huge, binary searching that single row can be faster than staircase from a corner; if both `m` and `n` are large, staircase drastically beats a full scan. Thus never claim "staircase is always faster than per-row binary search" solely by algorithm name. Bounds also depend on matrix shape.

When a problem **guarantees global row-major order**, we can use binary search O(log(mn)) instead of staircase O(m+n). When only row/column order is guaranteed, pick the strategy valid under that guarantee; never strengthen assumptions on your own.

### 6.2. Preprocessing is not free

When input is **not yet** sorted and we decide to sort it:

- Sorting each row incurs per-row sorting cost and alters element positions, so post-sort indices are no longer original indices.
- Sorting all `mn` elements and redistributing them row-major can take O(mn log(mn)) comparisons under standard comparison sorting, plus copy or allocation costs if any.
- For a single query, an O(mn) scan is usually simpler than sorting upfront. For many queries on static data, upfront preprocessing can pay off, provided it is included in total cost.

If input is already **guaranteed** to have an ordered structure, do not re-verify every cell per query. If you want to verify rectangular shape, iterating `m` rows takes O(m). If you want to verify every row and column is actually nondecreasing, you generally must inspect O(mn) data. If these checks are placed **inside** every search call, total function complexity must include them; the table earlier counts **only the search step on precondition-compliant data**.

### 6.3. Which output is needed?

- **Existence / any coordinate:** staircase suffices for row/column nondecreasing matrices; binary search suffices for global row-major order.
- **First row-major coordinate in a row-major matrix:** use global lower bound.
- **First row-major coordinate when only rows are sorted:** scan rows top-down and return lower bound in the first row containing `target`.
- **Count all copies of `target` in global row-major order:** find lower bound and upper bound (first index `> target`) on the virtual sequence and subtract; O(log(mn)).
- **Count all copies with row/column nondecreasing but not row-major:** do not subtract bounds on an unsorted virtual sequence. Consider counting per row via two binary searches and summing; O(m log(n+1)) time.
- **Mixed query/update workloads:** mutating cells can break row, column, or row-major invariants. After updates, order-based pruning is no longer guaranteed unless the invariant is maintained or another structure is used.

## 7. Full Java 17+ program: three ordering forms

The program below implements three methods under three different preconditions:

1. `findEachRowSorted`: requires only each row nondecreasing; returns first row-major coordinate.
2. `findStaircase`: requires both rows and columns nondecreasing; returns any matching coordinate.
3. `findFlatBinary`: requires global row-major nondecreasing; uses lower bound and returns first row-major coordinate.

**Shared precondition:** every matrix passed in is a non-null `int[][]` with non-null rows of equal length. The methods do not scan to verify rectangularity or sortedness, preserving the search step's own complexity. On untrusted input, validate the contract once at ingress before running queries; never run these methods on precondition-violating inputs.

Save to **`OrderedMatrixSearchDemo.java`**:

~~~java
public final class OrderedMatrixSearchDemo {
    record Cell(int row, int col) {}

    private static final Cell NOT_FOUND = new Cell(-1, -1);

    // Precondition: rectangular matrix; each row nondecreasing.
    static Cell findEachRowSorted(int[][] matrix, int target) {
        for (int r = 0; r < matrix.length; r++) {
            int[] current = matrix[r];
            int n = current.length;

            if (n == 0 || target < current[0] || target > current[n - 1]) {
                continue;
            }

            int low = 0;
            int high = n;
            while (low < high) {
                int mid = low + (high - low) / 2;
                if (current[mid] < target) {
                    low = mid + 1;
                } else {
                    high = mid;
                }
            }

            if (low < n && current[low] == target) {
                return new Cell(r, low);
            }
        }
        return NOT_FOUND;
    }

    // Precondition: rectangular matrix; rows and columns nondecreasing.
    static Cell findStaircase(int[][] matrix, int target) {
        int m = matrix.length;
        if (m == 0) {
            return NOT_FOUND;
        }
        int n = matrix[0].length;
        if (n == 0) {
            return NOT_FOUND;
        }

        int r = 0;
        int c = n - 1;
        while (r < m && c >= 0) {
            int value = matrix[r][c];
            if (value == target) {
                return new Cell(r, c);
            }
            if (value > target) {
                c--;
            } else {
                r++;
            }
        }
        return NOT_FOUND;
    }

    // Precondition: rectangular matrix; row-major nondecreasing.
    static Cell findFlatBinary(int[][] matrix, int target) {
        int m = matrix.length;
        if (m == 0) {
            return NOT_FOUND;
        }
        int n = matrix[0].length;
        if (n == 0) {
            return NOT_FOUND;
        }

        long total = (long) m * n;
        long low = 0;
        long high = total;

        // Lower bound on virtual row-major sequence [0, total).
        while (low < high) {
            long mid = low + (high - low) / 2;
            int r = (int) (mid / n);
            int c = (int) (mid % n);
            int value = matrix[r][c];

            if (value < target) {
                low = mid + 1;
            } else {
                high = mid;
            }
        }

        if (low == total) {
            return NOT_FOUND;
        }
        int r = (int) (low / n);
        int c = (int) (low % n);
        return matrix[r][c] == target ? new Cell(r, c) : NOT_FOUND;
    }

    private static String format(Cell result) {
        return result.row() == -1
                ? "not found"
                : "(" + result.row() + "," + result.col() + ")";
    }

    public static void main(String[] args) {
        int[][] rowColumn = {
            {1, 4, 7, 11, 15},
            {2, 5, 8, 12, 19},
            {3, 6, 9, 16, 22},
            {10, 13, 14, 17, 24},
            {18, 21, 23, 26, 30}
        };

        int[][] global = {
            {1, 3, 5, 7},
            {10, 11, 16, 20},
            {23, 30, 34, 60}
        };

        int[][] rowsOnly = {
            {1, 4, 9, 13},
            {2, 3, 8, 11},
            {-5, 0, 7, 20}
        };

        int[][] duplicates = {
            {1, 2, 2},
            {2, 2, 4}
        };

        System.out.println("Row/column 5: "
                + format(findStaircase(rowColumn, 5)));
        System.out.println("Row/column 20: "
                + format(findStaircase(rowColumn, 20)));
        System.out.println("Global 3: "
                + format(findFlatBinary(global, 3)));
        System.out.println("Global 13: "
                + format(findFlatBinary(global, 13)));
        System.out.println("Rows only 7: "
                + format(findEachRowSorted(rowsOnly, 7)));
        System.out.println("Rows only 11: "
                + format(findEachRowSorted(rowsOnly, 11)));
        System.out.println("Duplicates first 2: "
                + format(findFlatBinary(duplicates, 2)));
        System.out.println("Duplicates staircase 2: "
                + format(findStaircase(duplicates, 2)));
        System.out.println("Empty: "
                + format(findStaircase(new int[0][0], 9)));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac OrderedMatrixSearchDemo.java
java OrderedMatrixSearchDemo
~~~

Exact output:

~~~text
Row/column 5: (1,1)
Row/column 20: not found
Global 3: (0,1)
Global 13: not found
Rows only 7: (2,2)
Rows only 11: (1,3)
Duplicates first 2: (0,1)
Duplicates staircase 2: (0,2)
Empty: not found
~~~

**Result explanation:**

- `rowColumn` has nondecreasing rows/columns without global row-major order. Staircase finds 5 at row 1 column 1; 20 is absent so it returns not found.
- `global` is row-major sorted. Binary search maps the virtual index to row/column to find 3 at `(0,1)`; 13 does not appear.
- `rowsOnly` requires only each row ascending. Finds 7 at `(2,2)` and 11 at `(1,3)`.
- `duplicates` satisfies both ordering forms. Row-major lower bound locates the first copy of 2 at `(0,1)`; staircase immediately returns 2 at `(0,2)`. Both are valid for "find one position"; only the first meets "first row-major position".
- `new int[0][0]` has 0 rows, so it holds no values. For `new int[3][0]`, each row has 0 columns and searches likewise return not found.

**Performance guarantees of the three functions:** counting only search operations on contract-compliant inputs, `findEachRowSorted` takes O(m log(n+1)) for n>0, `findStaircase` takes O(m+n), `findFlatBinary` takes O(log(mn+1)), all in O(1) auxiliary space. Printing output, building matrices in code, and any added structural or ordering verification are separate costs.

## 8. Empty matrices, jagged arrays, duplicates, and contract checks

### 8.1. Do not confuse 0 rows with 0 columns

Java permits:

~~~java
int[][] noRows = new int[0][0]; // m=0
int[][] noColumns = new int[3][0]; // m=3, n=0
~~~

Neither has any data cells. Functions must check the row count before reading `matrix[0]`, and check the column count before setting `c=n-1` or evaluating `mid/n`. Dividing by `n` when `n=0` throws `ArithmeticException`; accessing `matrix[0]` when `m=0` throws `ArrayIndexOutOfBoundsException`.

### 8.2. Non-rectangular matrices require a separate contract

Example:

~~~java
int[][] jagged = {
    {1, 3},
    {2},
    {4, 6, 8}
};
~~~

This is a valid Java `int[][]`, yet **not a rectangular matrix**. Formulas `r = k/n` and `c = k%n` with a shared `n` no longer map every cell properly. Staircase starting at column `n-1` can also go out of bounds on shorter rows.

If inputs may be malformed, validate once upon ingestion:

~~~java
// Illustrative code: place in a Java class if used standalone.
static void requireRectangular(int[][] matrix) {
    if (matrix == null) {
        throw new IllegalArgumentException("null matrix");
    }
    if (matrix.length == 0) {
        return;
    }
    if (matrix[0] == null) {
        throw new IllegalArgumentException("null row");
    }
    int n = matrix[0].length;
    for (int r = 1; r < matrix.length; r++) {
        if (matrix[r] == null || matrix[r].length != n) {
            throw new IllegalArgumentException("ragged matrix");
        }
    }
}
~~~

Checking row lengths across `m` rows takes O(m) time. Verifying that every row/column is truly nondecreasing normally requires inspecting relevant elements, typically O(mn). Never report a function as "O(log(mn))" if every query scans O(mn) to check preconditions before searching.

With a jagged array where **each row is independently sorted**, per-row binary search still works using each row's own length. However, rectangular conventions, corner traversal, and virtual-index mapping must be redesigned.

### 8.3. Are duplicate elements valid?

Yes. **Nondecreasing** order allows equal elements. When encountering `a[r][c] == target`, staircase can return immediately because it found **a valid position**, though it does not guarantee the smallest row/column coordinate.

Lower bound on a guaranteed row-major nondecreasing sequence gives the **first** occurrence. If the **last** is needed, find upper bound (first index greater than `target`) and step back by one, after confirming `target` actually appears.

If a problem guarantees all values are **distinct**, multiple coordinates do not arise; however, do not add that assumption yourself when natural language merely says "ascending" without clarifying strictly increasing vs. nondecreasing.

### 8.4. Sort order and comparators

For `int` values, `<`, `>`, and `==` have direct meaning. For objects, strings, or composite keys, the comparison used to order the matrix must match the comparison used to detect a match. Never prune via `Comparator` A while testing target equality with a different relation without a proof.

For cells with huge numbers or long strings, a single comparison may no longer be O(1) under bit/character cost models. The comparison count formulas stay valid, yet runtime must multiply or add the key-comparison cost.

## 9. Why can the wrong strategy miss elements?

### 9.1. Using global binary search on a matrix sorted only by rows/columns

Matrix:

~~~text
1  4  7
2  5  8
3  6  9
~~~

satisfies nondecreasing rows and columns. Yet the row-major sequence `[1,4,7,2,5,8,3,6,9]` is not ascending. For `target=2`, virtual-array binary search can skip over `2`; specifically, standard lower bound for `target = 2` returns `k = 1`, pointing to `4` at `(0,1)` rather than `2` at `(1,0)`, thus reporting "not found" when checking only that cell. The bug lies in the **unmet precondition**, not in `k/n`.

### 9.2. Using staircase when only rows are sorted

Matrix:

~~~text
1  4  9  13
2  3  8  11
-5  0  7  20
~~~

has ascending rows, but its first column is not ascending. At a corner, concluding a column can be eliminated because "everything below is larger than the current cell" can fail. For example, with target `8`, at `(0,3)=13` moving left works, yet eliminating columns at other steps is unsound because columns are unordered. **Do not use staircase** if only sorted rows are given.

### 9.3. Checking only the diagonal or overall value shape

A matrix whose top-left corner is minimum and bottom-right corner is maximum is **insufficient** to imply every row/column is sorted. Never infer row/column monotonicity from four corners or a handful of examples. The invariant must be guaranteed by the specification or validly verified.

## 10. Further analysis: multiple queries, updates, and matrix shape

If there are `q` independent queries on the same **unmodified** matrix, no new data structure is needed for the searches above:

- Row-major sorted matrix: **O(q log(mn+1))** time for `q` binary searches.
- Row/column nondecreasing matrix: **O(q(m+n))** time for `q` staircase searches.
- Row-only nondecreasing matrix: **O(qm log(n+1))** worst-case time for `q` per-row binary searches.

These exclude the O(mn) cost of **reading the input**, building the matrix, and outputting `q` answers. If accounting end-to-end, include those costs.

If `q` is very large or the problem asks different questions (counting elements `≤ x`, finding `k` smallest elements, first coordinate, updating values...), consider preprocessing, indexing, or exploiting special structure. Avoid building extra structures for just a single simple query.

**When updating a cell:** modifying `a[r][c]` can break row, column, or row-major order. After an update, order-based algorithms cannot continue unless you prove the property still holds. For example, replacing a mid-row element with a huge number breaks row sortedness; moving a row-end value above the next row's start breaks row-major order even if individual rows stay sorted.

**Very flat or very tall matrices:** with `m=1`, binary search on one row is O(log n), whereas staircase from a corner can take O(n). With `n=1`, global binary search on a single row-major sorted column is O(log m), whereas staircase can take O(m). Always pick the method matching the **strongest guarantee actually present** and suited to both dimensions.

## 11. Boundary tests and counterexample test suite

| Case | Data | Expected result / check |
|---|---|---|
| Zero rows | `new int[0][0]` | Not found, do not read `a[0]` |
| Rows present, zero columns | `new int[3][0]` | Not found, avoid division by 0 |
| Single matching cell | `[[5]]`, target 5 | `(0,0)` |
| Single non-matching cell | `[[5]]`, target 6 | `(-1,-1)` |
| One sorted row | `[[1,3,5,9]]`, target 5 | `(0,2)`; binary search valid |
| One sorted column | `[[1],[4],[7]]`, target 4 | `(1,0)` |
| Negative numbers and 0 | `[[-5,-1,0],[3,4,9]]` | Standard integer comparison |
| Row-major duplicates | `[[1,2,2],[2,2,4]]`, target 2 | Lower bound returns `(0,1)` |
| Row/col nondecreasing, not row-major | `[[1,4,7],[2,5,8],[3,6,9]]` | Only staircase or per-row search guaranteed |
| Only rows ascending | `[[1,4,9,13],[2,3,8,11],[-5,0,7,20]]` | Per-row search; no staircase or global binary |
| Absent target, smaller than entire matrix | Any sorted matrix, tiny target | Returns not found without out-of-bounds reads |
| Absent target, larger than entire matrix | Any sorted matrix, huge target | Returns not found |
| Target at corner | Row/col ascending matrix, target at top-right | Staircase can return on step 1 |
| Matrix with uneven row lengths | `[[1,3],[2],[4,6,8]]` | Violates rectangular contract for staircase/virtual binary |
| Dimensions where `m*n` overflows `int` | Large theoretical matrix | Cast to `long` before multiplying |

**Property-based testing idea:** on small matrices, use a full scan as a reference oracle for **existence**. Generate inputs meeting each ordering guarantee and run the matching algorithm across many targets (present and absent). If a coordinate is returned, verify it is within bounds and equals `target`; if not found is returned, verify the full scan also misses it. For lower bound, also check that no matching coordinate precedes it in row-major order.

Test-matrix generators should preserve exact invariants:

- **Rows only sorted:** generate and sort each row independently; intentionally make columns non-monotonic to catch overly strong assumptions.
- **Rows and columns sorted:** generate each cell at least the max of top and left neighbors plus a nonnegative delta; intentionally create non-row-major cases.
- **Row-major sorted:** generate one nondecreasing sequence and distribute it row by row.

Testing an algorithm on a matrix **violating its preconditions** tests the input contract, not a counterexample disproving the algorithm on valid inputs. Nonetheless, precondition-violating counterexamples are great for showing why that algorithm must not be picked.

## 12. Common pitfalls and how to avoid them

1. **Equating "rows and columns ascending" with "row-major ascending".** An order inversion between one row's end and the next row's start breaks global binary search. Verify the row-boundary condition before using virtual binary search.
2. **Using staircase on a row-only sorted matrix.** Without column ordering, eliminating a column lacks proof.
3. **Starting at the wrong corner or stepping the wrong way.** Top-right rules are `value>target → left`, `value<target → down`; bottom-left uses `value>target → up`, `value<target → right`.
4. **Mixing up virtual-sequence indices.** Correctly use `r=k/n` and `c=k%n` where `n` is the **column count**, not row count.
5. **Overflow when computing cell count.** `long total = m*n` still overflows `int` before assignment. Write `(long)m*n`.
6. **Forgetting empty matrices.** Reading `matrix[0]` with 0 rows, or dividing by `n` when `n=0`, causes runtime errors.
7. **Overlooking duplicates.** Staircase returns one position, not necessarily the first. For first row-major position, use lower bound on row-major data or search rows in order.
8. **Confusing found with lower bound.** The first position `≥ target` is not guaranteed to equal `target`; check equality explicitly.
9. **Passing jagged Java arrays.** `int[][]` does not automatically enforce uniform row lengths. Validate or document the contract clearly.
10. **Folding structural verification into search and still claiming O(log(mn)).** If every query scans the whole matrix to verify sortedness, each query costs O(mn).
11. **Sorting arbitrarily and forgetting original coordinates.** Sorting changes cell coordinates; stay clear on which matrix the coordinates belong to.
12. **Using vague "ascending" terminology.** Clarify strictly increasing vs. nondecreasing, since duplicates affect return semantics.
13. **Using linear search instead of a proven pruning rule.** Full scan stays right yet misses the speedup when the matrix is ordered; read the spec to choose a faster valid strategy.

### Problem-solving checklist

- How many rows `m` and columns `n` does the matrix have; is it rectangular and non-null?
- Does the problem **guarantee** rows sorted, rows/columns sorted, or global row-major sorted?
- Do you need any coordinate, the first coordinate, occurrence count, or just a boolean?
- Are duplicates allowed, and is the comparison consistent with the ordering?
- When discarding a row, column, or virtual half, what invariant proves discarded cells cannot contain the answer?
- Are `k/n`, `k%n`, and boundary condition `low<high` correct?
- Have you handled `m=0`, `n=0`, single cell, missing target, boundary target, and duplicates?
- Can `m*n` overflow `int`, and is `(long)` cast before multiplying?
- Are input validation/sorting and multiple-query costs accounted for separately?

**Conclusion:** "An ordered matrix" does not uniquely determine one algorithm. **Sorted rows alone** allow per-row binary search; **sorted rows and columns** allow corner pruning in O(m+n); **global row-major order** allows virtual-index binary search in O(log(mn)). The right choice comes from **preconditions and elimination invariants**, not the 2D shape of the data.