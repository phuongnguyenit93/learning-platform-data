# Two-Dimensional Queries and How Cost Grows with Dimension

## 1. When a Range Query No Longer Lies on a Single Line

In a one-dimensional array, range queries typically ask about elements from index l to r: sum, minimum, maximum, or count of elements satisfying a condition. However, much data is indexed by two coordinates:

- Maps with horizontal and vertical axes.
- Score tables with rows and columns.
- Digital images with width and height.
- Sales data by time and region.
- Point sets in the plane with coordinates (x, y).

In such cases, the query region is usually a rectangle rather than a line segment. For example, we want to compute the sum of all cells inside a rectangle with top-left corner (x1,y1) and bottom-right corner (x2,y2).

This is a **two-dimensional range query**, a special case of an **orthogonal range query**. In d dimensions, a general query region is a box with boundaries parallel to the coordinate axes.

Difficulty grows as dimensionality increases: data tables may require more cells, inclusion-exclusion sums and subtractions involve more corners, and index structures typically need more memory and extra search layers.

In the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson focuses on 2D rectangular queries and how costs change when scaling to higher dimensions. We will distinguish dense grids from sparse point sets, build 2D prefix sums, use a 2D Fenwick tree when point updates occur, compare with segment trees and range trees, and derive how to select a structure by data type and workload.

**After this lesson, you will be able to:**

1. Describe rectangular queries on a matrix or two-dimensional point set.
2. Use inclusion-exclusion to compute a rectangle sum from a 2D prefix sum table.
3. Distinguish structures suitable for static data versus data with updates.
4. Implement static 2D sum queries and a 2D Fenwick tree.
5. Explain why a d-dimensional query can require 2^d corners in the prefix sum formula.
6. Estimate memory and time growth as dimensionality increases.
7. Choose among prefix sums, Fenwick trees, segment trees, range trees, and direct scanning.

## 2. Two-Dimensional Data Models

There are two common models. They share the same query geometry but differ in storage representation.

### 2.1. Dense Grid or Matrix

We have a matrix A with n rows and m columns. Each cell (i,j) holds a value:

\[
A[i][j],\quad 0\le i<n,\quad 0\le j<m.
\]

A rectangular query selects rows r1 through r2 and columns c1 through c2. Using inclusive endpoints:

\[
Q=[r_1,r_2]\times[c_1,c_2].
\]

Example:

```text
       c0  c1  c2  c3  c4
    +---+---+---+---+---+
r0  | 1 | 2 | 3 | 4 | 5 |
    +---+---+---+---+---+
r1  | 6 | 7 | 8 | 9 | 1 |
    +---+---+---+---+---+
r2  | 2 | 3 | 4 | 5 | 6 |
    +---+---+---+---+---+
r3  | 7 | 8 | 9 | 1 | 2 |
    +---+---+---+---+---+

Query [r1..r2] × [c1..c3]
selects a rectangle of 2 rows and 3 columns.
```

In a dense matrix, every position in the domain can exist, even cells holding 0.

### 2.2. Sparse Point Set

In coordinate space, data may consist solely of a set of points:

\[
P=\{(x_i,y_i,w_i)\mid 1\le i\le N\}.
\]

Each point has coordinates (xi,yi) and may carry weight wi. A rectangular query asks for the total weight, point count, or a listing of points inside:

\[
[x_1,x_2]\times[y_1,y_2].
\]

The coordinate domain can be huge while the actual number of points is small. For instance, a map has integer coordinates from 0 to one billion yet stores only a few hundred thousand locations. Creating a billion-by-billion matrix is infeasible; a sparse structure or coordinate compression is required.

### 2.3. Must Clearly Specify the Coordinate Domain

For grids, dimensions n × m define the valid domain. For point sets, coordinates may be negative, large, real-valued, or discrete. Specify:

- Whether queries use closed boundaries [x1,x2] or half-open boundaries [x1,x2).
- Whether points lying exactly on boundaries are included.
- Whether multiple points can share identical coordinates.
- Whether the value at a coordinate is one cell, one point, or an aggregation of multiple records.

Defining boundaries upfront helps prevent off-by-one bugs in formulas and code.

## 3. Types of Region Queries

A region query does not have just one output type.

| Query type | Question | Example |
| --- | --- | --- |
| Sum | What is the total weight in the region? | Total revenue in a time–region box |
| Count | How many points/cells are in the region? | Number of stores inside a rectangle |
| Min/Max | Minimum/maximum value in the region? | Peak temperature in an image patch |
| Reporting | Which points lie inside the region? | Listing map locations |
| Conditional aggregate | Total of records matching an extra filter? | Total delivered orders |

A structure supporting sum does not automatically support min/max or point reporting efficiently. Choose the structure based on the aggregate and actual query type.

### 3.1. Sum Queries and Associativity

Addition is associative and has identity element 0:

\[
(a+b)+c=a+(b+c),\qquad a+0=a.
\]

More importantly, addition has subtraction, allowing us to compute subrange sums by adding and subtracting prefix sums. Min and max lack a similar inverse: from the minimums of two prefix regions, you cannot recover the minimum of a rectangle via inclusion-exclusion.

That is why 2D prefix sums are natural for sums and counts, but do not automatically solve every kind of region query.

## 4. Two-Dimensional Prefix Sum Table

For matrix A, define the prefix sum:

\[
P[i][j]=\sum_{0\le r<i,\ 0\le c<j} A[r][c].
\]

We use a table P of size (n+1) × (m+1). Row 0 and column 0 are all zeros. Thus P[i][j] is the sum of the rectangle from the top-left corner down to before row i and column j.

With 0-based matrix indexing, the build formula is:

\[
P[i+1][j+1]
=A[i][j]+P[i][j+1]+P[i+1][j]-P[i][j].
\]

The two prefixes above and to the left are added; their intersection was added twice, so it is subtracted once.

### 4.1. Inclusion-Exclusion Illustration When Building Prefix Sums

```text
P[i][j+1]       P[i+1][j]
    +----------------+
    |       A[i][j]  |
    |                |
    +----------------+

The overlap between the two prefixes is counted twice.
Subtract P[i][j] so each cell is counted once.
```

## 5. Rectangle Sum via Four Corners

We want to compute the matrix sum over the inclusive rectangle:

\[
r_1\le r\le r_2,\qquad c_1\le c\le c_2.
\]

From the prefix sum table, take the prefix up to the bottom-right corner, subtract the portion above, subtract the portion to the left, and add back the intersection subtracted twice:

\[
\begin{aligned}
S={}&P[r_2+1][c_2+1]\\
&-P[r_1][c_2+1]\\
&-P[r_2+1][c_1]\\
&+P[r_1][c_1].
\end{aligned}
\]

This is the four-corner inclusion-exclusion formula.

### 5.1. Why Add Back the Top-Left Corner?

The two subtracted regions are:

- Rows above r1.
- Columns to the left of c1.

Their intersection lies in the top-left rectangle. This intersection was subtracted twice, whereas initially it was counted only once in the large prefix. Hence it must be added back once.

```text
                 c1          c2
          +----------------------+
          | region A|            |
     r1   +---------+------------+
          |         |            |
          |         |  queried   |
          |         |  region    |
     r2   +---------+------------+

Sum of queried region:
large prefix - top prefix - left prefix + intersection prefix.
```

## 6. Implementing 2D Prefix Sums in Python

The class below takes a rectangular matrix, builds the prefix table once, and returns an object capable of querying many rectangles.

```python
class PrefixSum2D:
    def __init__(self, matrix):
        rows = len(matrix)
        cols = len(matrix[0]) if rows else 0

        if any(len(row) != cols for row in matrix):
            raise ValueError("matrix must be rectangular")

        self.rows = rows
        self.cols = cols
        self.prefix = [
            [0] * (cols + 1)
            for _ in range(rows + 1)
        ]

        for r in range(rows):
            row_running = 0
            for c in range(cols):
                row_running += matrix[r][c]
                self.prefix[r + 1][c + 1] = (
                    self.prefix[r][c + 1] + row_running
                )

    def rectangle_sum(self, r1, c1, r2, c2):
        # Input indices are 0-based, both endpoints included.
        if not (0 <= r1 <= r2 < self.rows):
            raise IndexError("invalid row range")
        if not (0 <= c1 <= c2 < self.cols):
            raise IndexError("invalid column range")

        p = self.prefix
        return (
            p[r2 + 1][c2 + 1]
            - p[r1][c2 + 1]
            - p[r2 + 1][c1]
            + p[r1][c1]
        )


matrix = [
    [1, 2, 3, 4],
    [5, 6, 7, 8],
    [9, 1, 2, 3],
]

prefix = PrefixSum2D(matrix)
assert prefix.rectangle_sum(0, 0, 2, 3) == 51
assert prefix.rectangle_sum(1, 1, 2, 2) == 16
assert prefix.rectangle_sum(0, 1, 1, 2) == 18
```

### 6.1. Complexity

For an n × m matrix:

- Build prefix table: O(nm).
- Prefix memory: O(nm).
- Each rectangle query: O(1).

If there is only one query, building the prefix table can cost more than scanning the rectangle directly. Prefix sums pay off when there are many queries on the same static data.

## 7. Data Updates Change the Structure Choice

2D prefix sums in the previous section suit matrices that do not change after building the table. If one cell changes, many prefixes below and to the right can be affected.

For example, adding delta to A[1][1] changes every P[i][j] with i > 1 and j > 1. In the worst case, updating prefix sums directly takes O(nm).

If the workload consists of:

- Updating the value at a cell.
- Querying sums of many rectangles.

we need a structure supporting both operations efficiently, such as a **two-dimensional Fenwick tree** (*2D Binary Indexed Tree*) or a 2D segment tree.

### 7.1. Quick Selection Table

| Workload | Structure to consider |
| --- | --- |
| Static matrix, many sum queries | 2D prefix sum |
| Matrix with point updates and sum queries | 2D Fenwick tree |
| Min/max queries or combine operations without inverse | 2D segment tree or specialized structure |
| Sparse point set, large coordinates | Coordinate compression, sparse Fenwick, or range tree |
| Very few queries | Direct region scan |

## 8. Two-Dimensional Fenwick Trees

A 1D Fenwick tree stores block sums to support point updates and prefix queries in O(log n). The two-dimensional version applies the same idea along both axes.

We use a tree array of size (n+1) × (m+1) with 1-based internal indexing.

Two index helpers:

\[
lowbit(i)=i\ \&\ (-i).
\]

- On point update (x,y), step up through Fenwick blocks along both dimensions.
- On prefix query (x,y), step down through blocks along both dimensions.

Each loop along one dimension takes O(log n) or O(log m) steps. Nesting both dimensions yields O(log n log m).

### 8.1. Point Update

Suppose we want to add delta to cell (x,y) given 0-based input coordinates. Convert to 1-based:

\[
i=x+1,\qquad j=y+1.
\]

For each i, update all j in the Fenwick block chain:

```text
i = x + 1
while i <= n:
    j = y + 1
    while j <= m:
        tree[i][j] += delta
        j += lowbit(j)
    i += lowbit(i)
```

### 8.2. Prefix Query

Prefix (x,y) is the sum of cells in rows 0..x and columns 0..y. If x < 0 or y < 0, the empty prefix has sum 0.

```text
result = 0
i = x + 1
while i > 0:
    j = y + 1
    while j > 0:
        result += tree[i][j]
        j -= lowbit(j)
    i -= lowbit(i)
```

Each prefix query takes O(log n log m).

## 9. Implementing a 2D Fenwick Tree

The version below supports adding delta at a cell and querying the sum of a closed rectangle. It uses a dense grid with known dimensions.

```python
class Fenwick2D:
    def __init__(self, rows, cols):
        if rows < 0 or cols < 0:
            raise ValueError("dimensions must be non-negative")

        self.rows = rows
        self.cols = cols
        self.tree = [
            [0] * (cols + 1)
            for _ in range(rows + 1)
        ]

    @staticmethod
    def _lowbit(index):
        return index & -index

    def add(self, row, col, delta):
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            raise IndexError("cell outside the grid")

        i = row + 1
        while i <= self.rows:
            j = col + 1
            while j <= self.cols:
                self.tree[i][j] += delta
                j += self._lowbit(j)
            i += self._lowbit(i)

    def prefix_sum(self, row, col):
        # Closed prefix [0..row] x [0..col].
        if row < 0 or col < 0:
            return 0
        if row >= self.rows or col >= self.cols:
            raise IndexError("prefix endpoint outside the grid")

        result = 0
        i = row + 1
        while i > 0:
            j = col + 1
            while j > 0:
                result += self.tree[i][j]
                j -= self._lowbit(j)
            i -= self._lowbit(i)
        return result

    def rectangle_sum(self, r1, c1, r2, c2):
        if not (0 <= r1 <= r2 < self.rows):
            raise IndexError("invalid row range")
        if not (0 <= c1 <= c2 < self.cols):
            raise IndexError("invalid column range")

        return (
            self.prefix_sum(r2, c2)
            - self.prefix_sum(r1 - 1, c2)
            - self.prefix_sum(r2, c1 - 1)
            + self.prefix_sum(r1 - 1, c1 - 1)
        )


bit = Fenwick2D(3, 4)
bit.add(0, 0, 1)
bit.add(0, 1, 2)
bit.add(1, 1, 6)
bit.add(2, 3, 5)

assert bit.rectangle_sum(0, 0, 2, 3) == 14
assert bit.rectangle_sum(0, 1, 1, 1) == 8

bit.add(1, 1, 4)  # increment cell (1, 1) by 4
assert bit.rectangle_sum(1, 1, 1, 1) == 10
```

### 9.1. Complexity Analysis

For an n × m grid:

| Operation | Time |
| --- | ---: |
| add(row, col, delta) | O(log n log m) |
| prefix_sum(row, col) | O(log n log m) |
| rectangle_sum(...) | O(log n log m) |
| Memory | O(nm) |

A rectangle query calls four prefix sums, yet the constant factor 4 leaves the asymptotic bound at O(log n log m).

### 9.2. Value Assignment Updates

The Fenwick tree above supports delta additions. To assign a cell from old to new, call:

\[
add(row,col,new-old).
\]

To do so, the application must store the current value of each cell or have a way to retrieve it. A Fenwick tree does not directly expose single-cell values without a region query.

## 10. Example Comparing Prefix Sums and 2D Fenwick

Suppose the initial matrix is:

```text
1  2  0
3  4  1
0  2  5
```

Total matrix sum is 18.

- 2D prefix sums build the table once; querying the entire matrix returns 18 in O(1).
- If center cell (1,1) increases from 4 to 7, the old prefix table is no longer accurate. Rebuilding takes O(nm).
- 2D Fenwick takes add(1,1,3) in O(log n log m) and then queries the new region sum as 21.

If data is static with millions of queries, prefix sums can be substantially faster. If updates and queries interleave, Fenwick trees fit better.

## 11. Two-Dimensional Segment Trees

A 2D segment tree can be viewed as a segment tree over rows, where each node of the outer tree holds a segment tree over columns. Another construction uses nested segment trees.

For a dense matrix:

- Rectangular queries for suitable combine operations typically cost around O(log n log m).
- Updating one cell typically costs O(log n log m).
- Nested structures can require O(nm) memory with a large constant factor, depending on implementation.

Segment trees are more flexible than Fenwick trees for many combine operations, especially when no simple inverse exists. However, code and memory overhead are higher.

Do not treat all 2D segment trees as identical implementations: how outer trees, inner trees, lazy propagation, and combine operations are stored determines exact complexity and constant factors.

### 11.1. When Is a 2D Segment Tree Needed?

Consider it when:

- Min/max or a combine operation other than sum is needed.
- Region updates and queries interleave.
- A Fenwick tree cannot support the required operation.
- Data size and memory budget permit it.

For additive point updates and sums, 2D Fenwick is usually simpler.

## 12. Range Trees for Sparse Point Sets

If there are only N points in the plane, an n × m matrix can waste vast amounts of empty cells. A **Range tree** is a spatial indexing structure for region queries over point sets.

Basic 2D idea:

1. Build a search tree over the x-coordinate.
2. Each node additionally stores a list or secondary structure of points in its subtree, sorted by y.
3. An x-interval query decomposes into several canonical subtrees.
4. On each secondary y-structure, find points whose coordinates lie in [y1,y2].

For a standard balanced 2D range tree:

- Storage space is typically O(N log N).
- Point-reporting query time is typically O(log² N + k), where k is the number of returned points.
- Preprocessing is typically O(N log N) under standard construction.

Variants using fractional cascading can eliminate one log factor in queries, at the trade-off of more complex construction and maintenance of secondary structures.

### 12.1. Reporting vs. Aggregates

Range trees are typically introduced for reporting queries: returning the list of points inside a rectangle. If only total weight or point count is needed, sum/count metadata can be stored in secondary structures and combined.

Do not add + k to every query when the query returns only a single total. The k term represents the cost of outputting k points in a reporting problem.

## 13. KD-Trees and Spatial Indexing

A **KD-tree** partitions space axis by axis:

- The first level splits along x.
- The next level splits along y.
- Subsequent levels alternate axes or choose the axis with wider spread.

Each node represents a point or a splitting region. A rectangular query skips regions entirely outside the query and collects regions completely inside it.

KD-trees are often useful for spatial search, nearest neighbors, and region queries on point sets. Performance depends on construction method, point distribution, dimensionality, and query shape. In the worst case, the tree may visit many nodes or nearly the entire dataset.

For dynamic data with continuous insertions/deletions, KD-trees also need rebalancing or rebuilding strategies. No single simple bound fits every data distribution and every query shape.

## 14. From Two Dimensions to d Dimensions

In d dimensions, an orthogonal region has the form:

\[
R=[l_1,r_1]\times[l_2,r_2]\times\dots\times[l_d,r_d].
\]

Each dimension has an independent interval. A point lies in the region if all its coordinates satisfy the corresponding dimension's bounds.

Examples:

- 1D: a segment on a number line.
- 2D: a rectangle.
- 3D: a rectangular box.
- 4D: a box over four attributes, such as time, x, y, and price level.

Visual shapes are hard to draw when d > 3, yet the Cartesian product definition remains clear.

## 15. Inclusion-Exclusion Has 2^d Corners

In one dimension, a range sum comes from two prefixes:

\[
S(l,r)=P(r)-P(l-1).
\]

In two dimensions, there are four prefix corners. In three dimensions, eight corners. In general, each dimension offers two boundary choices in the inclusion-exclusion formula, yielding:

\[
\boxed{2^d\text{ prefix terms}.}
\]

Define the d-dimensional prefix P(a1,...,ad) as the sum of all cells with coordinates from 1 to ai along each axis; if any ai equals 0, the prefix is 0. Under this definition, the closed box sum can be written:

\[
S(R)=
\sum_{b\in\{0,1\}^{d}}
(-1)^{d-\sum_i b_i}
P(q_1(b_1),\ldots,q_d(b_d)),
\]

where q_i(1)=r_i and q_i(0)=l_i-1 using 1-based integer indexing. Each binary vector picks either the right boundary or just before the left boundary in each dimension. After building a dense prefix table, one query takes 2^d prefix reads and additions/subtractions, i.e., O(2^d) time.

### 15.1. Term Count by Dimension

| Dimensions d | Prefixes to combine | Shape |
| ---: | ---: | --- |
| 1 | 2 | Segment |
| 2 | 4 | Rectangle |
| 3 | 8 | Box |
| 4 | 16 | 4D box |
| 5 | 32 | 5D box |
| 10 | 1,024 | 10D box |

The term count grows exponentially with dimension. The formula remains correct, yet direct implementation becomes heavy when d is large.

### 15.2. Three-Dimensional Example

For box [x1..x2] × [y1..y2] × [z1..z2], there are eight prefixes:

- Add the prefix at the right-right-right corner.
- Subtract three prefixes taking the preceding boundary in one coordinate.
- Add three prefixes taking the preceding boundary in two coordinates.
- Subtract the prefix taking the preceding boundary in all three coordinates.

The alternating sign pattern is inclusion-exclusion.

## 16. Memory Cost Grows with Dimension

If each dimension has M positions and we store a dense tensor, the number of cells is:

\[
M^d.
\]

Examples:

| Positions per axis M | 2D | 3D | 4D |
| ---: | ---: | ---: | ---: |
| 100 | 10,000 | 1,000,000 | 100,000,000 |
| 1,000 | 1,000,000 | 1,000,000,000 | 1,000,000,000,000 |

Even with just 1,000 positions per axis, a 4D tensor already has one trillion cells. Thus dense storage is usually feasible only at low dimensions or small axis sizes.

### 16.1. Growth by Product of Axis Sizes

If dimensions have distinct sizes n1, n2, ..., nd, the cell count is:

\[
\prod_{i=1}^{d}n_i.
\]

Not every dimension needs the same size. Even a single high-cardinality axis can push a dense tensor over budget.

### 16.2. Sparse Structures Omit Non-Existent Cells

If there are only N actual points and N is much smaller than the product of domain sizes, consider:

- Hash map by coordinates.
- Sparse Fenwick tree with offline coordinate compression.
- Range tree or KD-tree.
- Spatial blocking or hierarchical spatial partitioning.

Sparse structures do not automatically make every query constant-time; they trade space for indexing and search work.

## 17. d-Dimensional Fenwick Trees and Logarithmic Cost

A Fenwick tree extends to d dimensions. Each point update runs nested Fenwick loops across all dimensions. With sizes n1, ..., nd, an update or prefix query costs:

\[
O\left(\prod_{i=1}^{d}\log n_i\right).
\]

If every dimension has roughly n positions:

\[
O((\log n)^d).
\]

A box query uses 2^d prefix queries via inclusion-exclusion, giving time order:

\[
O\left(2^d(\log n)^d\right)
\]

for a direct implementation with comparable dimension sizes.

A dense Fenwick array still needs O(∏ n_i) memory. Dense tensors can be avoided using sparse Fenwicks or compressed structures, at the expense of more intricate implementation.

## 18. Coordinate Compression for Sparse Data

Suppose x-coordinates are:

\[
\{10,\ 1{,}000{,}000,\ 9{,}000{,}000{,}000\}.
\]

If only order needs to be preserved, compress them to:

\[
\{1,2,3\}.
\]

Coordinate compression replaces large values with rank indices:

1. Collect coordinates to support.
2. Deduplicate and sort.
3. Assign 1-based or 0-based indices to each coordinate.
4. Use compressed indices in the data structure.
5. When querying, use binary search to map real boundaries to rank boundaries.

### 18.1. Two-Dimensional Compression

For point sets (x,y), the x and y axes can be compressed independently if the structure only needs per-axis order. However, creating an |X| × |Y| matrix can still be too large when points are sparse.

A compressed 2D Fenwick tree for offline-updatable points typically uses an outer Fenwick tree over x; at each outer Fenwick node, store the list of y-coordinates appearing in that node's range along with a small inner Fenwick tree. Each point is recorded in only O(log N) y-lists, keeping memory around O(N log N) instead of O(|X||Y|). Under standard implementation, point updates and prefix queries take O(log² N); rectangle queries combining four prefixes remain O(log² N).

This structure is more complex than a dense 2D Fenwick array. It usually requires knowing the updatable coordinate set upfront; if arbitrary new coordinates arrive dynamically, a rebuild strategy or another dynamic structure is needed.

### 18.2. Query Boundaries After Compression

If queries use closed intervals [x1,x2], find:

- The first index with coordinate >= x1.
- The last index with coordinate <= x2.

If queries use half-open intervals [x1,x2), find:

- The first index with coordinate >= x1.
- The first index with coordinate >= x2 as the exclusive end boundary.

Do not use dictionary lookup for query boundaries if boundaries do not necessarily appear in the data; use lower_bound/bisect to find the proper insertion position.

## 19. Counting and Summing Over Point Sets

If each point has weight w, treat it as a point update into an additive structure:

- To count points, use weight 1.
- To sum weights, use w.
- To sum revenue, use the point's revenue value.

A rectangular query uses the exact same structure, differing only in the added value.

If multiple records share coordinates:

- Aggregate them into one point with combined weight.
- Or store individual records separately if ID-level reporting is needed.

For count/sum, aggregating is simple. For record-listing queries, retain distinct identifiers or a payload list at each coordinate.

## 20. Aggregates That Cannot Use Direct Prefix Subtraction

Prefix sums work via subtraction. For other operations:

- min: cannot get rectangle min by subtracting two prefix mins.
- max: no subtraction to strip extra regions.
- gcd: no general inverse.
- OR: cannot generally remove included elements via XOR/OR in all cases.

Alternative structures:

| Aggregate | Structures to consider |
| --- | --- |
| Sum/count with point updates | 2D Fenwick |
| Static sum/count | 2D prefix sum |
| Min/max with updates | 2D segment tree or specialized structure |
| Static min/max | Multi-dimensional sparse table or suitable decomposition |
| Listing points in box | Range tree, KD-tree |

Exact selection still depends on updates, query counts, domain size, and output requirements.

## 21. Workflow for Choosing a Multi-Dimensional Query Structure

Before implementing, answer:

1. Is the data a dense grid or a sparse point set?
2. How many dimensions are there, and what is each dimension's size?
3. Do queries need sum, count, min/max, or element listing?
4. Is the data static or updated?
5. Are updates changing a point's value, inserting new points, or deleting points?
6. Are all possible coordinates known ahead of time?
7. Are queries or updates more frequent?
8. Does the memory budget permit a dense tensor?

### 21.1. Common Workload Patterns

**Static image, many region sum queries:** 2D prefix sums usually fit. One O(nm) build, O(1) per query.

**Data table with continuous point updates:** 2D Fenwick fits sum/count. Updates and queries take O(log n log m).

**Sparse locations on a map:** Range trees or KD-trees fit better than a dense matrix. Pick based on point reporting, counting, or nearest neighbor needs.

**High-dimensional data:** Consider coordinate compression, sparse structures, blocking, or dimensionality reduction by leveraging domain semantics. Avoid allocating a dense tensor simply because the general formula permits it.

**Very few queries:** Direct scanning of points or cells can be simpler and faster than building an index.

## 22. Common Mistakes

### Mistake 1 — Confusing Closed and Half-Open Indices

Prefix formulas and code must follow the same convention. This lesson uses 0-based inclusive inputs, while the prefix table has a sentinel row and column.

### Mistake 2 — Forgetting to Add Back the Overlap Region

In the four-corner formula, the top-left region is subtracted twice. Add back the overlap prefix.

### Mistake 3 — Storing Only Endpoints Appearing in Edges/Points

In graphs or spatial data, isolated elements or empty regions can still carry meaning. Maintain the domain or element set separately when required.

### Mistake 4 — Using Prefix Sums on Mutable Data Without Updating the Table

One point change affects many prefixes. Under frequent updates, use Fenwick/segment trees or rebuild based on workload.

### Mistake 5 — Using Fenwick for Min/Max Like Sum

Standard Fenwick relies on addition and delta updates. General region min/max requires another structure or constrained variants.

### Mistake 6 — Assuming a d-Dimensional Query Just Adds One Loop

The number of inclusion-exclusion corners grows as 2^d; dense grid memory grows as the product of dimension sizes.

### Mistake 7 — Compressing Coordinates and Still Allocating the Product of All Axes

Compression shrinks individual axis ranges, yet the product of distinct coordinates can still be huge. Sparse data needs a suitable sparse structure.

### Mistake 8 — Forgetting Duplicate Coordinates

Multiple records can share coordinates. For sum/count, combine them; for reporting, preserve distinct IDs or payloads.

### Mistake 9 — Ignoring Negative Weights in Sums

Prefix sums and Fenwick sums still work with negative values because addition/subtraction remain valid. There is no need to assume non-negative cells.

### Mistake 10 — Equating Aggregate Queries with Reporting Queries

Returning a single sum does not require listing every point. Reporting adds cost proportional to the number of output items k.

### Mistake 11 — Allocating Dense Arrays in Large Spaces

Two or three dimensions can already consume vast memory; higher dimensions multiply tensor size. Estimate cell counts before allocating.

### Mistake 12 — Failing to Validate Query Boundaries

Check r1 <= r2, c1 <= c2, and that all indices lie in valid domains. For real coordinates, define closed/half-open boundaries explicitly.

## 23. Self-Check Exercises

**Exercise 1 — Prefix formula.** For a 3×3 matrix, write the formula for P[2][2] in terms of matrix cells.

**Exercise 2 — Four corners.** Why must the rectangle sum formula contain four prefix terms?

**Exercise 3 — Computing sum.** Matrix is [[1,2,3],[4,5,6],[7,8,9]]. Compute the sum of rows 1..2 and columns 0..1 using 0-based indexing.

**Exercise 4 — Updates.** Why can modifying one cell change many values in a 2D prefix table?

**Exercise 5 — 2D Fenwick.** If a matrix has 1,024 rows and 2,048 columns, what is the time order of a point update?

**Exercise 6 — Isolated vertices / empty cells.** Why must the coordinate set or vertex set be stored separately if elements appear in no records?

**Exercise 7 — Number of corners.** How many prefixes are in inclusion-exclusion for a 3D box query? What about 5D?

**Exercise 8 — Memory.** Each dimension has 500 positions. How many cells does a dense 3D tensor have? How many in 4D?

**Exercise 9 — Choosing a structure.** Static matrix data with only rectangle sum queries. What should you use and why?

**Exercise 10 — Dynamic updates.** Data has interleaved point updates and sum queries. Why is 2D Fenwick better than static prefix sums?

**Exercise 11 — Min.** Why can't you get rectangle min via a four-prefix-min formula analogous to sum?

**Exercise 12 — Sparse data.** There are one billion coordinate positions but only 100,000 points. Why shouldn't you allocate a dense matrix? Name two alternatives.

**Exercise 13 — Coordinate compression.** If a query has boundary x=15 while no point has exact x=15, why must you use lower_bound instead of a direct coordinate dictionary lookup?

**Exercise 14 — Reporting.** A range tree returns k points inside a region. Why does its complexity include a +k term?

### Selected Answer Hints

- **Exercise 1:** P[2][2] = A[0][0] + A[0][1] + A[1][0] + A[1][1].
- **Exercise 2:** Add the large prefix, subtract the top and left parts, then add back the overlap subtracted twice.
- **Exercise 3:** 4+5+7+8 = 24.
- **Exercise 4:** Every prefix whose bottom-right corner lies at or below/right of the modified cell includes that cell.
- **Exercise 5:** O(log 1024 × log 2048), i.e., O(log n log m).
- **Exercise 6:** If elements are inferred only from incident records, elements not appearing in any record disappear from the model.
- **Exercise 7:** 3D needs 8; 5D needs 32.
- **Exercise 8:** 3D has 500³ = 125,000,000 cells; 4D has 500⁴ = 62,500,000,000 cells.
- **Exercise 9:** 2D prefix sum; O(nm) build, O(1) query.
- **Exercise 10:** 2D Fenwick updates points and queries regions in O(log n log m); prefix sums would require updating many cells.
- **Exercise 11:** Min lacks an inverse to cancel excess regions; prefix minimums do not retain enough info about the overlap.
- **Exercise 12:** A dense matrix would have one trillion cells; use a range tree, KD-tree, or sparse Fenwick after coordinate compression.
- **Exercise 13:** Query boundaries can fall between compressed coordinates; lower_bound finds the right rank position even without an exact key match.
- **Exercise 14:** Every result must be output, so writing k points alone takes Ω(k).

## 24. Key Takeaways

Two-dimensional queries ask about rectangles over a matrix or point set; d-dimensional queries ask about an orthogonal box. For static data and addition, 2D prefix sums build in O(nm) and query rectangles in O(1) via four corners. Under point updates, 2D Fenwick supports updates and sum queries in O(log n log m) on dense grids. 2D segment trees fit more combine operations; range trees and KD-trees are useful for sparse point sets and spatial queries. Scaling to d dimensions gives 2^d inclusion-exclusion prefixes, logarithmic cost across all axes for d-dimensional Fenwick, and dense tensor memory equal to the product of dimension sizes. Distinguish dense/sparse data, static/dynamic workloads, and aggregate/reporting queries, and check memory budgets before choosing a structure.
