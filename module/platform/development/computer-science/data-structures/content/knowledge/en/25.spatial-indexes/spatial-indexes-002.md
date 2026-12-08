# Spatial Grids and Partitioning the Domain into Cells

A **spatial grid** partitions a coordinate domain into uniform cells and stores each point or object in the cell(s) containing it. Instead of comparing a query against the entire dataset, we identify the relevant cells and inspect only the objects inside those cells.

In a 2D uniform grid, each cell is identified by two integer indices (i, j). Given grid origin (x₀, y₀) and cell size (sₓ, sᵧ), the point (x, y) belongs to cell:

\[
i=\left\lfloor\frac{x-x_0}{s_x}\right\rfloor,\qquad
j=\left\lfloor\frac{y-y_0}{s_y}\right\rfloor.
\]

A grid can be stored using a two-dimensional array when the domain is finite and dense, or a hash map that creates only populated cells when the domain is wide and sparse. When querying a region, we retrieve the cells intersecting that region, collect candidates, and then perform exact coordinate/geometric checks to filter out objects that lie in the same cell but outside the query region.

This lesson belongs to the **Spatial Indexes** chapter of the data structures course. We will cover partitioning a domain into cells, coordinate mapping, storing and updating points, rectangular range queries, analyzing the effect of cell size, and comparing uniform grids with other spatial indexes.

## Learning Objectives

After this lesson, you will be able to:

- Explain why partitioning a domain into cells reduces the number of objects that must be checked.
- Compute cell indices from coordinates using the floor function.
- Distinguish between a dense grid and a sparse grid (spatial hash).
- Choose consistent cell boundary conventions so no points are missed.
- Implement point insertion, deletion, update, and rectangular range queries.
- Distinguish the candidate set from the exact query result.
- Analyze cost in terms of visited cells and candidate count.
- Choose cell size based on data density, object size, and query patterns.
- Handle multi-cell objects, out-of-domain data, and negative coordinates.
- Recognize when a quadtree, k-d tree, or R-tree is more appropriate.

## 1. Why Partition the Domain into Cells?

Suppose a map contains hundreds of thousands of store points. A query asks, "Which stores lie within a rectangular region around the city center?" Scanning the entire dataset would require checking every point on each query, costing O(n).

A spatial grid exploits coordinate locality: nearby points tend to fall into the same cell or neighboring cells. A region query only needs to examine the cells intersecting that region.

~~~text
The coordinate domain is divided into uniform cells:

       x →
    +-----+-----+-----+-----+
    |     |  •  |     |  •  |
    +-----+-----+-----+-----+
    |  •  |  •  |  •  |     |
    +-----+-----+-----+-----+
    |     |     |  •  |  •  |
    +-----+-----+-----+-----+
    |  •  |     |     |     |
    +-----+-----+-----+-----+
  y ↓

Each • is a data point.
~~~

If the query region covers only a small portion of the domain, distant cells do not need to be checked.

### A Grid Does Not Eliminate Exact Checking

A cell covers many positions. If a query region cuts across a cell, that cell may contain both points inside and points outside the region. Therefore, the grid produces a **candidate set**; the algorithm must filter candidates using the exact geometric condition.

This is a common two-phase pattern in spatial indexes:

1. **Broad phase:** find cells that may contain results.
2. **Narrow phase:** check each candidate object using exact geometry or business rules.

## 2. Coordinate Domain and Cell Size

In a two-dimensional domain, we typically consider a rectangle:

\[
D=[x_{\min},x_{\max})\times[y_{\min},y_{\max}).
\]

A uniform grid has a cell size along each axis:

- sₓ: cell width.
- sᵧ: cell height.

If square cells of side s are used, then sₓ=sᵧ=s. Dimensions must be positive.

The grid origin (x₀,y₀) is the starting coordinate of the cell indexing system. For a finite domain, (x₀,y₀)=(x_min,y_min) is commonly chosen, whereas a sparse grid can use a fixed origin such as (0,0) and support negative indices.

### Number of Rows and Columns in a Finite Grid

Given width W=x_max−x_min and height H=y_max−y_min:

\[
columns=\left\lceil\frac{W}{s_x}\right\rceil,\qquad
rows=\left\lceil\frac{H}{s_y}\right\rceil.
\]

If W or H is not divisible by the cell size, the last row/column may only partially cover a cell. There is no need to force the domain to be divisible by sₓ or sᵧ.

For example, the domain [0,10)×[0,6) with square cells of side 2 has 5 columns and 3 rows:

~~~text
y
6  +-----+-----+-----+-----+-----+
   |     |     |     |     |     |
4  +-----+-----+-----+-----+-----+
   |     |     |     |     |     |
2  +-----+-----+-----+-----+-----+
   |     |     |     |     |     |
0  +-----+-----+-----+-----+-----+ → x
   0     2     4     6     8    10
~~~

## 3. Mapping Coordinates to Cell Indices

Given grid origin (x₀,y₀) and cell size (sₓ,sᵧ), the cell indices of point (x,y) are:

\[
cell_x=\left\lfloor\frac{x-x_0}{s_x}\right\rfloor,\qquad
cell_y=\left\lfloor\frac{y-y_0}{s_y}\right\rfloor.
\]

Use floor to take the greatest integer not exceeding the quotient, i.e., rounding down toward negative infinity.

Example with origin (0,0) and square cells of side 10:

| Point | Cell Index |
|---|---|
| (2, 3) | (0, 0) |
| (9.9, 5) | (0, 0) |
| (10, 5) | (1, 0) |
| (−0.1, 5) | (−1, 0) |
| (25, 31) | (2, 3) |

### Why Not Cast to `int`?

In many languages, casting a floating-point number to an integer truncates the fractional part toward zero. For negative coordinates, that differs from floor:

\[
\lfloor -0.1\rfloor=-1,\qquad int(-0.1)=0.
\]

If truncation toward zero is used, point x=−0.1 will be misassigned to cell 0 instead of cell −1. In Python, use `math.floor`, not `int`, for this mapping.

### Half-Open Cells and Boundary Rules

Each cell along the x-axis is defined as:

\[
[x_0+i s_x,\ x_0+(i+1)s_x).
\]

The cell includes the left boundary and excludes the right boundary. Thus, a point lying exactly at x=x₀+i·sₓ belongs to cell i, not cell i−1. The same rule applies to the y-axis.

The half-open convention ensures each point belongs to exactly one cell, even when coordinates lie directly on grid lines. For a finite domain [x_min,x_max), a point with x=x_max lies outside the domain; the system must reject it, expand the domain, or apply a different boundary policy consistently.

## 4. Dense Grid and Sparse Grid

There are two ways to store cells:

### Dense Grid

Uses a two-dimensional array with a slot for every cell, including empty cells.

~~~text
grid[row][column] -> list of IDs in the cell
~~~

Advantages:

- O(1) cell access via two array indices.
- Easy to iterate over a contiguous region of cells.
- Suitable for finite, moderately sized domains where many cells contain data.

If the domain origin is (x_min,y_min), the column index is cell_x and the row index is cell_y. Before indexing the array, check 0≤cell_x<columns and 0≤cell_y<rows; coordinates outside the finite domain must be handled according to the chosen policy.

Disadvantages:

- Must allocate rows×columns cells.
- Large domains with only a few points waste memory.
- Expanding the domain may require reallocating/copying the array.

### Sparse Grid

Stores only populated cells in a hash map:

~~~python
cells[(cell_x, cell_y)] = {point_id_1, point_id_2}
~~~

Advantages:

- Allocates no structure for empty cells.
- Supports negative coordinates and very large domains.
- Flexibly adds/removes populated cells.

Disadvantages:

- Hash map and set overhead.
- Region traversal must generate the indices of cells to examine.
- Hash map access is expected O(1), though hash table worst-case is not strictly O(1).

### Spatial Hashing Does Not Discard Coordinates

In a sparse grid, the dictionary key is the integer index pair (cell_x, cell_y). The hash map uses a hash function to locate a bucket but still compares full keys to distinguish cells. Internal hash collisions do not mean two different spatial cells are merged into one.

True point coordinates must be retained for exact filtering after collecting candidates. Storing only cell indices is insufficient for answering arbitrary geometric queries.

## 5. Storing Points in a Grid

For point data, each point is assigned an ID and coordinates. We store two mappings:

- `points[id] = (x, y)` to retrieve the true coordinates.
- `cells[(i, j)]` is the set of IDs of points in that cell.

When inserting a point:

1. Compute the cell containing the point.
2. Add the ID to that cell's set.
3. Store the point's coordinates by ID.

When deleting:

1. Read the old coordinates from `points`.
2. Compute the old cell.
3. Remove the ID from the cell's set.
4. If the cell has no remaining points, remove the cell key from the hash map.
5. Delete the ID from `points`.

When updating coordinates, move the ID from the old cell to the new cell. If the point remains in the same cell, only the true coordinates need updating.

### Why Use a Set of IDs?

A set prevents storing the same ID twice in a cell and supports removal by ID. When an object can span multiple cells, sets also help deduplicate candidates gathered across multiple cells.

If the application allows multiple records with identical coordinates, each record still gets its own ID; coordinates should not be used as IDs when co-located records must be distinguished.

## 6. Implementing a Sparse Spatial Grid for 2D Points

The following example uses square cells of side `cell_size` and a hash map keyed by cell index pairs. The grid does not bound the coordinate domain; negative indices are supported naturally.

Each point has a unique, hashable ID and real coordinates. Reinserting an existing ID moves that point out of its old cell before saving the new coordinates.

~~~python
import math


class SpatialGrid:
    def __init__(self, cell_size, origin=(0.0, 0.0)):
        if not math.isfinite(cell_size) or cell_size <= 0:
            raise ValueError("cell_size must be positive and finite")

        self.cell_size = float(cell_size)
        self.origin_x = float(origin[0])
        self.origin_y = float(origin[1])
        if not math.isfinite(self.origin_x) or not math.isfinite(self.origin_y):
            raise ValueError("origin coordinates must be finite")
        self.cells = {}   # (cell_x, cell_y) -> set of point IDs
        self.points = {}  # point_id -> (x, y)

    def _cell_of(self, x, y):
        i = math.floor((x - self.origin_x) / self.cell_size)
        j = math.floor((y - self.origin_y) / self.cell_size)
        return i, j

    def insert(self, point_id, x, y):
        x = float(x)
        y = float(y)
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("coordinates must be finite")

        if point_id in self.points:
            self.remove(point_id)

        cell = self._cell_of(x, y)
        self.cells.setdefault(cell, set()).add(point_id)
        self.points[point_id] = (x, y)

    def remove(self, point_id):
        if point_id not in self.points:
            return False

        x, y = self.points.pop(point_id)
        cell = self._cell_of(x, y)
        bucket = self.cells[cell]
        bucket.remove(point_id)

        if not bucket:
            del self.cells[cell]

        return True

    def update(self, point_id, x, y):
        if point_id not in self.points:
            raise KeyError(point_id)
        self.insert(point_id, x, y)

    def query_rect(self, xmin, ymin, xmax, ymax):
        bounds = (xmin, ymin, xmax, ymax)
        if not all(math.isfinite(value) for value in bounds):
            raise ValueError("query bounds must be finite")
        if xmin > xmax or ymin > ymax:
            raise ValueError("invalid rectangle")

        ix0, iy0 = self._cell_of(xmin, ymin)
        ix1, iy1 = self._cell_of(xmax, ymax)

        candidates = set()
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                candidates.update(self.cells.get((ix, iy), ()))

        # Exact filtering: intersecting cells may contain points outside the region.
        return {
            point_id
            for point_id in candidates
            if xmin <= self.points[point_id][0] <= xmax
            and ymin <= self.points[point_id][1] <= ymax
        }


grid = SpatialGrid(cell_size=10)
grid.insert("a", 2, 3)
grid.insert("b", 9.9, 5)
grid.insert("c", 10, 5)
grid.insert("negative", -0.1, 5)

assert grid.query_rect(0, 0, 10, 10) == {"a", "b", "c"}
assert grid.query_rect(-1, 0, 0, 10) == {"negative"}

grid.update("a", 25, 25)
assert grid.query_rect(0, 0, 10, 10) == {"b", "c"}

assert grid.remove("b") is True
assert grid.remove("b") is False
assert grid.query_rect(0, 0, 10, 10) == {"c"}
~~~

### Why Does the Query Use Closed Boundaries?

In the example, the query rectangle is interpreted as:

\[
[x_{\min},x_{\max}]\times[y_{\min},y_{\max}].
\]

Because the right boundary is included, if xmax lies directly on a grid line, the cell to the right of that line is also examined. This may generate extra candidates, but it never misses boundary points; the exact coordinate filtering step determines the final result.

If the application uses half-open query rectangles [xmin,xmax)×[ymin,ymax), the ending cell index can be computed using an appropriate ceil rule or taking the next lower index below the right boundary. What matters is that the query boundary convention matches the application's geometric convention.

### Why Use a Hash Map with Tuples?

The key (i,j) is the exact identifier of the cell. A Python dictionary hashes the tuple for fast lookup and then still compares the full tuple on hash collisions. Two cells with different indices are never merged merely because their hash codes match.

### Finite Coordinates

The code validates that coordinates and query bounds are finite numbers. NaN and infinity do not fit normal floor and partitioning rules; if the application domain requires them, a dedicated policy must be defined rather than letting them enter the grid.

## 7. Rectangular Region Queries

Given a query rectangle, we can find the starting and ending cell indices along each axis:

\[
i_0=\left\lfloor\frac{x_{\min}-x_0}{s_x}\right\rfloor,\qquad
i_1=\left\lfloor\frac{x_{\max}-x_0}{s_x}\right\rfloor.
\]

Similarly for j₀ and j₁. Under the closed-boundary convention, iterate over cells:

\[
i_0\le i\le i_1,\qquad j_0\le j\le j_1.
\]

The number of cells to examine is:

\[
C=(i_1-i_0+1)(j_1-j_0+1).
\]

These cells form the candidate set. Then check whether each point satisfies:

\[
x_{\min}\le x\le x_{\max},\qquad
y_{\min}\le y\le y_{\max}.
\]

### Illustrating Broad Phase and Narrow Phase

~~~text
+-----+-----+-----+-----+
|     |  •  |  •  |     |
+-----+-----+-----+-----+
|  •  | [#######]  |  •  |
+-----+ [##•##] +-----+
|     |  •  |     |     |
+-----+-----+-----+-----+

[####] is the query region.
Intersecting cells are examined; some points in those cells
may still lie outside the actual rectangle.
~~~

The diagram illustrates the idea: a query may cut across cells, so not every point in a selected cell can be treated as a result.

### Radius Query Around a Point

The query "which points lie within radius r of (x,y)?" is not rectangular. We can first examine the enclosing square [x−r,x+r]×[y−r,y+r], then filter exactly by Euclidean distance:

\[
(x_p-x)^2+(y_p-y)^2\le r^2.
\]

The grid narrows down candidates; the distance calculation determines which points lie inside the circle. Never return all points in the cells as if they were all within distance r of the center.

## 8. Choosing Cell Size

Cell size s directly affects both the number of cells to traverse and the number of candidates per cell.

### Cells Too Small

- Each cell contains few points, so false candidates are usually low.
- A fixed-size region query may intersect very many cells.
- Each large object may need to be stored in many cells.
- A hash map may accumulate very many cell keys, increasing overhead.

### Cells Too Large

- Region queries touch fewer cells.
- Each cell may contain very many points, forcing the exact filter to inspect many candidates.
- A small query might pull in nearly all data in a large cell.
- Dense regions easily become bottlenecks.

| Cell Size | Cells to Examine | Candidates per Cell | Cost to Store Large Objects |
|---|---|---|---|
| Small | Usually many | Usually few | May duplicate across many cells |
| Large | Usually few | Usually many | Fewer cells |
| Appropriate | Balanced for workload | Balanced for workload | Balanced for object size |

### Practical Selection

There is no single optimal cell size for every dataset. Start with a size close to the common query radius or typical object size, then measure:

- Average number of cells each query traverses.
- Average and high-percentile candidate counts.
- Average points per cell and the skew between dense and sparse cells.
- Number of cells an object spans.
- Memory used by cells and IDs.

If data is unevenly distributed, a single fixed size may produce extremely crowded central cells and many empty peripheral cells. In that case, consider hierarchical structures or adaptive partitioning.

## 9. Objects Spanning Multiple Cells

Zero-size points belong to only one cell. However, rectangles, 3D boxes, or simulation bodies can span multiple cells.

A common approach is to **register the object in every cell intersecting its bounding box**:

1. Compute the object's bounding box.
2. Compute the minimum and maximum cell indices along each axis.
3. Add the ID to every cell within that index range.
4. When querying, collect IDs from intersecting cells.
5. Use a set to deduplicate IDs, then perform exact geometric checks.

For example, an object spanning 2 columns and 2 rows is stored in four cells. When a query cuts across multiple cells, the object's ID may appear multiple times; deduplication keeps one copy.

~~~text
+--------+--------+--------+
|        | ###### | ###### |
+--------+--------+--------+
|        | ###### | ###### |
+--------+--------+--------+
|        |        |        |
+--------+--------+--------+

A bounding box (#####) intersects multiple cells.
The same object ID is registered in the intersecting cells.
~~~

### Multi-Cell Storage Cost

If object k spans m_k cells, the total number of entries across buckets is:

\[
M=\sum_{k=1}^{n}m_k.
\]

Index memory scales with M rather than just n. The larger an object is relative to cell size, the higher m_k becomes. Track duplicated entries and remove the ID from all old cells when an object moves.

### Choosing Boundary Rules for Bounding Boxes

A bounding box can be treated as closed and registered in any cell touching its boundary; this creates extra candidates but is safe when exact filtering determines intersection. Alternatively, use half-open boxes and compute the ending cell with matching rules to reduce redundant registrations. Do not mix conventions between insert and query, or objects lying on a boundary may be missed.

## 10. Spatial Grids in Collision Detection

In physics simulations or games, checking every pair among n objects can require O(n²) comparisons. A spatial grid is often used in the **broad phase**:

1. Register each object's bounding box into the cells it covers.
2. For each cell, generate pairs of IDs co-occurring in that cell.
3. Deduplicate pairs because two objects may co-occur in multiple cells.
4. Check exact geometric intersection in the narrow phase.

If a cell contains q objects, the number of pairs generated in that cell can be O(q²). Thus, a grid reduces pairs when objects are evenly distributed but does not eliminate the worst case: if all objects gather in one cell, there are still O(n²) pairs.

For continuously moving objects, positions or bounding boxes must be updated before each simulation step. If an object stays within the same set of cells, only coordinates need updating; if it crosses cell boundaries, registrations must be moved to the new cells.

## 11. Extending to 3D and Higher Dimensions

In 3D, each cell has three integer indices:

\[
(i,j,k)=
\left(
\left\lfloor\frac{x-x_0}{s_x}\right\rfloor,
\left\lfloor\frac{y-y_0}{s_y}\right\rfloor,
\left\lfloor\frac{z-z_0}{s_z}\right\rfloor
\right).
\]

The sparse grid key becomes a three-element tuple. A box query region iterates over the index ranges along all three axes and then filters exactly.

In d dimensions, the cell index is a vector:

\[
cell_t=\left\lfloor\frac{x_t-o_t}{s_t}\right\rfloor,\quad t=1,\ldots,d.
\]

The idea remains unchanged, but the number of intersecting cells grows as the product of cell counts along each dimension. Thus uniform grids are mostly practical in 2D/3D; in higher dimensions, neighboring cell counts explode and other structures may be better suited.

## 12. Time and Space Complexity

Let:

- n: number of points.
- C: number of cells the query must traverse.
- k: number of candidate points inside those cells.
- m: number of populated cells.
- M: total number of entries when objects are stored across multiple cells.

For a sparse grid of points, each point belongs to only one cell:

| Operation | Expected Cost | Notes |
|---|---:|---|
| Compute cell index | O(1) | A few arithmetic operations |
| Insert point | O(1) | Hash map + set |
| Remove point | O(1) | Given ID |
| Update point | O(1) | Remove from old cell and add to new cell |
| Rectangular query | O(C+k) | Traverse cells and filter candidates |
| Space | O(n+m) | Points and populated cells |

These are expected bounds for hash map/set operations and assume each coordinate calculation takes O(1). If the query region spans very many cells, C can be large even when few points lie inside the region.

For a dense grid, memory for the cell array is O(rows×columns), plus memory for points. For multi-cell objects, index memory is O(M+m), where M can be many times larger than n.

### Worst-Case

If all n points fall into the same cell and a query passes through that cell, k=n so the query costs O(n). A grid does not guarantee logarithmic queries like a balanced tree; effectiveness depends on density and cell size relative to the workload.

## 13. Comparing with Other Spatial Indexes

| Structure | Space Partitioning | Best Suited When |
|---|---|---|
| Uniform grid | Uniform, fixed-size cells | Relatively uniform data, frequent updates |
| Spatial hash | Hash map keyed by cell index | Large/sparse domain, store only populated cells |
| Quadtree | Recursively divides a cell into four subcells | Non-uniform density, adaptive splitting needed |
| k-d tree | Partitions along coordinate axes | Point queries, nearest neighbor in low dimensions |
| R-tree | Groups bounding boxes with enclosing rectangles | Geometric objects with extent, GIS data |

Uniform grids are easy to implement and update, but struggle with highly non-uniform density using a single cell size. Quadtrees subdivide dense regions; R-trees generally suit bounding-box indexing of geometric objects; k-d trees are commonly used for point sets and nearest-neighbor queries.

No structure is best for all cases. Consider data distribution, object sizes, query types, update frequency, and memory limits.

## 14. Common Mistakes

1. **Using truncation toward zero instead of floor:** negative coordinates may be assigned to the wrong cell.
2. **Not defining cell boundaries:** points on grid lines may be stored twice or claimed by no cell.
3. **Mixing half-open cells with closed-boundary queries without being explicit:** points directly on a boundary may be missed.
4. **Treating every point in an intersecting cell as a result:** exact filtering by coordinates is required.
5. **Using cell coordinates instead of true coordinates:** exact narrow-phase filtering becomes impossible.
6. **Choosing a cell size that is too small:** queries must traverse too many cells and large objects span many cells.
7. **Choosing a cell size that is too large:** each cell holds too many candidates.
8. **Assuming uniform data distribution:** dense regions can turn a single cell into a bottleneck.
9. **Forgetting to remove an ID from the old cell on update:** a point may appear at both old and new locations.
10. **Not deleting empty cells:** the hash map retains buckets with no remaining data.
11. **Not deduplicating IDs:** multi-cell objects may appear multiple times in results.
12. **Storing a large object only in its center cell:** queries intersecting the rest of the object may miss it.
13. **Assuming a hash map eliminates all collisions:** hash maps handle internal collisions via key comparison; full cell keys must still be retained.
14. **Assuming queries are always O(1):** cost depends on cell count C and candidate count k.
15. **Using a uniform grid for extremely skewed density without measuring:** a quadtree or R-tree may be better suited.
16. **Not checking for NaN/infinity:** floor and coordinate comparisons lose meaning.
17. **Confusing broad phase and narrow phase:** a grid only produces candidates; it does not prove exact intersection.

## 15. Self-Check Exercises

Assume a square grid with origin (0,0), cell size 10, and using floor.

**Question 1.** Which cell does point (4,7) belong to?

**Question 2.** Which cell does point (10,7) belong to if cells use a closed left boundary and open right boundary?

**Question 3.** Which cell does point (−0.1,7) belong to? Why cannot `int` replace `floor`?

**Question 4.** How many columns and rows does domain [0,25)×[0,18) need with square cells of side 10?

**Question 5.** Why is a sparse grid more suitable than a dense grid when the domain is very large but contains only a few points?

**Question 6.** A rectangular query intersects 12 cells and collects 40 candidates. Why can the final result have fewer than 40 points?

**Question 7.** If an object spans 6 cells, how should it be handled so it appears only once in query results?

**Question 8.** State one consequence when cell size is too small and one consequence when cell size is too large.

**Question 9.** If all n points lie in the same cell, how much time can a query passing through that cell take?

**Question 10.** When using a grid for collision detection, why is a narrow phase still needed?

**Question 11.** If point coordinates are updated while the ID stays in the old bucket, what bug can occur?

**Question 12.** Name a scenario where a quadtree or R-tree may be better suited than a uniform grid.

### Suggested Answers

1. (0,0), because both coordinates lie in [0,10).
2. (1,0), because x=10 belongs to the cell starting at 10.
3. (−1,0), because floor(−0.01)=−1; truncating toward zero would yield 0 and assign the wrong cell.
4. columns=ceil(25/10)=3 and rows=ceil(18/10)=2.
5. A dense grid must allocate every cell, including empty ones; a sparse grid stores only populated cells.
6. Some candidates lie in intersecting cells whose true coordinates are outside the rectangle; exact filtering is required.
7. Collect IDs into a set or mark seen IDs before checking to deduplicate.
8. Small cells: many cells to traverse or large objects duplicated many times. Large cells: each cell holds many false candidates.
9. O(n) because all n points in the cell must be checked.
10. Bounding boxes in the same cell are only candidates; they may not actually intersect.
11. Queries in the new region may fail to find the point, while queries in the old region may return the moved point.
12. Quadtree when density is uneven and requires adaptive subdivision; R-tree when indexing many bounding boxes of geometric objects.

## Key Takeaways

A spatial grid partitions a domain into cells and maps coordinates to integer indices using floor. With origin (x₀,y₀) and cell size (sₓ,sᵧ), the indices are floor((x−x₀)/sₓ), floor((y−y₀)/sᵧ). Using half-open cells ensures each point belongs to exactly one cell; floor handles negative coordinates correctly.

A dense grid stores all cells in an array, suited for finite, dense domains. A sparse grid stores only populated cells in a hash map, suited for large, sparse domains. Range queries gather candidates from intersecting cells and then filter exactly using true coordinates/geometry.

Cell size balances the number of cells to traverse against the number of candidates per cell. For points, expected insert/remove is O(1), rectangular query is O(C+k), space is O(n+m); worst-case query remains O(n). Objects with extent can span multiple cells and require ID deduplication. When density is non-uniform or geometries are complex, consider a quadtree, k-d tree, or R-tree.
