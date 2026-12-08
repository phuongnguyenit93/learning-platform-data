# Comparing Point-Based Partitioning vs. Region-Based Partitioning

Spatial indexes organize data by coordinates to answer queries such as finding points within an area, finding the nearest object, or finding geometries intersecting a region. Without an index, a program typically must inspect all data sequentially, causing a query to take linear time in the number of objects.

There are two common organizational approaches: **point-based partitioning** and **region-based partitioning**. The core difference lies in how partition boundaries are created:

- Point-based partitioning uses the coordinates of data points as the basis for placing split lines.
- Region-based partitioning starts from a spatial domain and subdivides that domain into cells or subregions using geometric rules.

These two approaches are index-organization strategies, not merely a distinction between point-typed and polygon-typed input data. A system can use point data with either strategy; line or area data additionally requires handling extended geometry.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to read invariants and evaluate time and space complexity to select suitable structures. Spatial indexing is an application of that mindset: we choose partitioning methods, node structures, and query rules based on data shape as well as the operations to optimize.

## 1. Problem and General Concepts

Suppose each record has a two-dimensional position **(x, y)**. For geographic data, a position may also include elevation or other coordinate components. Common spatial queries include:

- **Range queries:** find all points lying inside a given rectangle or polygon.
- **Proximity / nearest-neighbor queries:** find the point closest to a query location, or all points within a given radius.
- **Intersection queries:** find lines, regions, or bounding boxes that intersect a query geometry.
- **Containment queries:** determine which object contains a point or another region.

An index typically stores extra information about the spatial region each node or cell represents. When querying, the program uses this information to eliminate branches guaranteed to hold no results quickly. The remaining data forms **candidates**; for complex geometries, the program still needs exact checks to discard candidates that do not actually satisfy the condition.

For example, a rectangular query only needs to examine branches whose regions intersect that rectangle. If a branch's region lies completely outside the query, the entire branch can be skipped without checking individual points inside.

## 2. Point-Based Partitioning

In point-based partitioning, data points determine the locations of one or more split lines. A node can store a representative point; that point's coordinate is used as a threshold to divide the dataset or search domain into parts.

### 2.1. k-d Trees

A k-d tree (k-dimensional tree) is a classic example. For two-dimensional data, each node selects an axis to split along:

1. At even depths, a node may split along the **x** axis; at odd depths, along the **y** axis.
2. The node selects a point and uses its coordinate on the active axis as the threshold.
3. Points with coordinates less than the threshold go to one branch; remaining points go to the other branch. The rule for points whose coordinate equals the threshold must be consistent.
4. Subsequent levels continue splitting along alternating axes or a defined axis schedule.

Each split line is a hyperplane perpendicular to the chosen axis. In two dimensions, an **x**-axis split line is vertical; a **y**-axis split line is horizontal.

For example, a node holding point **C(4, 4)** and splitting along the **x** axis can send points with **x < 4** to the left and points with **x >= 4** to the right. The two branches correspond to two half-planes. At the next level, each branch can be split along **y**.

To balance the tree, a common construction method picks the point with the median coordinate along the active axis. If each split divides the point set into two nearly equal parts, tree height is typically around **O(log n)**. If points are chosen arbitrarily or inserted in an adverse order, the tree can become skewed and reach height **O(n)**.

### 2.2. Point Quadtrees

A point quadtree also uses point coordinates to create boundaries, except each node divides the plane into four quadrants. For a node holding point **(x0, y0)**, two lines passing through coordinates **x0** and **y0** form four regions: southwest, northwest, southeast, and northeast. Each region has a corresponding child branch.

A new point is routed down the appropriate branch based on its position relative to the node's point. Because split positions depend on inserted points, insertion order strongly influences tree shape. Data inserted predominantly along one direction can produce a very deep tree.

### 2.3. Invariants and Characteristics

For a k-d tree, the key invariant is that every point in a subtree must satisfy all partitioning constraints from ancestor nodes. For instance, if the root's left branch enforces **x < 4**, no point anywhere in that branch may violate this condition. For a point quadtree, every point in a subtree must lie in the exact quadrant determined by the split points at its ancestors.

Advantages:

- Boundaries are placed according to the data, so the tree can adapt to point distribution.
- When the tree is balanced, searching and eliminating irrelevant branches is usually efficient.
- k-d trees support range and nearest-neighbor queries well in low-dimensional spaces.
- No need to pre-allocate a grid covering the entire coordinate domain.

Limitations:

- Trees can easily become unbalanced if split points or insertion orders are unfavorable.
- Dynamic insertions and deletions can skew the structure; some implementations must rebuild parts of the tree.
- As dimensionality rises, many branches can become candidates and pruning gains shrink.
- Coincident coordinates require tie-breaking rules, such as comparing a secondary identifier, grouping duplicates in the same node, or storing a list at the node.

## 3. Region-Based Partitioning

Region-based partitioning begins from a defined spatial domain, such as a rectangle covering the entire area to index. The domain is split into subcells according to geometric rules. Boundaries may be predetermined or created by bisecting the current region; point positions do not directly dictate split line coordinates.

### 3.1. Uniform Grids

A uniform grid (regular grid) divides the domain into fixed-size cells. Given grid origin **(xmin, ymin)**, cell width **w**, and cell height **h**, the cell indices containing point **(x, y)** can be computed by:

~~~text
column = floor((x - xmin) / w)
row    = floor((y - ymin) / h)
~~~

This calculation maps a point to a cell in constant time. Each cell stores a list of points or references to objects belonging to that cell. When querying a rectangle, only cells intersecting the rectangle need to be examined, followed by filtering objects inside those cells.

A grid works well when the coordinate domain and desired resolution are known in advance, and point insertions occur frequently. However, cell size directly affects efficiency:

- Overly large cells hold many points, forcing every query to inspect many candidates.
- Overly small cells increase the number of cells to manage and the number of cells a large query must traverse.
- If points cluster in one area, a few cells become very crowded while most cells remain empty.

A dense grid can be stored with an array when cell count is moderate, or a hash table can map cell coordinates to point lists so only populated cells are allocated.

### 3.2. Region Quadtrees

A region quadtree also divides a domain into four subregions, except split lines pass through the midpoint of the current region rather than through the coordinates of a data point. Each region can be subdivided further when point count exceeds a threshold, density is too high, or a target resolution is needed.

A rectangular region is divided into four parts:

~~~text
+-------------+-------------+
| Northwest   | Northeast   |
|             |             |
+-------------+-------------+
| Southwest   | Southeast   |
|             |             |
+-------------+-------------+
~~~

Subdivision can stop when a region holds no more than the allowed number of points, when cell side length drops below a minimum resolution, or when maximum depth is reached. Empty regions may be kept as empty nodes or omitted without creating child nodes, depending on implementation.

A region quadtree adapts to data density by subdividing deeper in point-dense areas. Although the decision to subdivide further may depend on point count inside the region, split line positions are still determined by the region's geometry: the lines pass through midpoints.

### 3.3. Invariants and Characteristics

For a grid or region quadtree, child cells must cover the parent region exactly and their interiors must not overlap. A clear boundary convention is required so a point lying on a split line belongs to only one cell. A common convention uses half-open intervals, such as **[xmin, xmax)** and **[ymin, ymax)**, with special handling for the outermost boundary.

Advantages:

- Region structures are easy to explain and make locating the cell containing a point straightforward.
- Uniform grids allow fast coordinate-to-cell mapping, convenient when adding data.
- Region quadtrees provide adaptive resolution: dense areas are subdivided finely while sparse areas remain coarse.
- Cells form natural units for work partitioning, storage, or parallel processing.

Limitations:

- Uniform grids can suffer uneven load distribution when data clusters in certain areas.
- Large queries may intersect very many cells; small cells increase cell-traversal overhead.
- Region quadtrees can grow deep when many points lie close together; depth limits or duplicate handling are needed.
- For lines or polygons spanning multiple cells, an object may need references from multiple cells. Queries must deduplicate results.

## 4. Example on the Same Point Set

Consider six points in the coordinate domain **[0, 10) × [0, 10)**:

| Point | Coordinates |
|---|---|
| A | (1, 2) |
| B | (2, 7) |
| C | (4, 4) |
| D | (7, 3) |
| E | (8, 8) |
| F | (9, 1) |

### 4.1. Using a k-d Tree

Choose **C(4, 4)** as the root and split along the **x** axis. Points with **x < 4** go to the left subtree (A and B); points with **x > 4** go to the right subtree (D, E, and F). Each subtree then continues splitting along the **y** axis.

The first boundary is the line **x = 4**. It is placed according to point C's coordinate. If the point set changes significantly, re-selecting median points can produce a more balanced tree.

### 4.2. Using a Region Grid

Divide the domain into four equal cells with lines **x = 5** and **y = 5**. Points are assigned to cells by position:

| Cell | Coordinate Domain | Points |
|---|---|---|
| Southwest | [0, 5) × [0, 5) | A, C |
| Northwest | [0, 5) × [5, 10) | B |
| Southeast | [5, 10) × [0, 5) | D, F |
| Northeast | [5, 10) × [5, 10) | E |

Lines **x = 5** and **y = 5** are determined by dividing the domain into four parts, independent of the positions of A, B, C, D, E, or F. If another point is added, the grid keeps the exact same boundaries.

### 4.3. Running the Same Range Query

Suppose we want points inside the rectangle **0 ≤ x ≤ 3** and **0 ≤ y < 5**.

- With the k-d tree, the query rectangle lies entirely on the **x < 4** side. We can skip the right subtree at the root and inspect the remaining points in the left subtree. A satisfies the condition; B is rejected because **y = 7**.
- With the grid, the rectangle intersects only the Southwest cell. We read A and C in that cell and check exact coordinates; A satisfies the condition, while C is rejected because **x = 4**.

Both indexes return the same result, though they prune differently. The k-d tree uses boundaries tied to split points; the grid uses fixed cell boundaries. For a different query, the number of branches or cells inspected may change.

## 5. Direct Comparison

| Criterion | Point-Based Partitioning | Region-Based Partitioning |
|---|---|---|
| Basis for boundary placement | Coordinates of representative points or data-derived coordinate values | Spatial domain, cell size, and region-subdivision rules |
| Examples | k-d tree, point quadtree | Uniform grid, region quadtree |
| Partition shape | k-d tree forms half-spaces; point quadtree splits by point into four regions | Cells cover the domain; quadtree splits parent region into four subregions |
| Adaptability | Depends on split-point selection and tree balance | Uniform grid does not adapt; region quadtree subdivides deeply in dense areas |
| Insertion | May require tree traversal; insertion order affects tree shape | Compute containing cell and append to that cell's list |
| Skewed distributions | Tree can become unbalanced with poor split points | Grid cells can get overloaded; quadtree can subdivide deeply in clusters |
| Range queries | Prune tree using partitioning constraints | Visit cells intersecting query region and filter candidates |
| Memory | Stores nodes, split points, and tree links; no need to store all domain cells | Stores cells or region nodes; dense grids may spend space on empty cells |
| Extended objects | Requires rules for storing geometry by region or bounding box | Objects can appear in multiple cells and require deduplication |

Neither strategy is always faster. Effectiveness depends on data distribution, query size and shape, dimensionality, update rate, and memory constraints.

## 6. Complexity and Key Operations

Let **n** denote the number of points, **k** the number of query results, and **c** the number of visited cells. The bounds below reflect typical models; skewed data, high dimensions, or specific implementations can perform worse.

### k-d Trees and Point Quadtrees

- **Building a k-d tree:** can achieve **O(n log n)** when medians are selected efficiently at each level. If the entire subset is re-sorted at every level, simple builds can take **O(n log² n)**.
- **Search or insertion:** typically around **O(log n)** when balanced and low-dimensional; worst case can be **O(n)** when skewed.
- **Range queries:** in 2D, balanced k-d trees typically have an **O(√n + k)** reference bound for orthogonal queries; worst case may still examine **O(n)** points.
- **Nearest-neighbor search:** typically prunes many branches in low dimensions, yet worst case remains **O(n)**. As dimensionality increases, pruning generally becomes less effective.
- **Deletion:** harder than insertion because partitioning constraints must be preserved. One approach rebuilds the affected subtree.

For a point quadtree, tree descent time depends on height **h**: operations can cost **O(h)**. A balanced tree has small height, but adverse insertion order can push **h** close to **n**.

### Uniform Grids and Region Quadtrees

- **Mapping a point to a grid cell:** **O(1)** when cell size and origin are known.
- **Adding a point to a cell:** typically **O(1)** if the cell list supports O(1) append without extra processing.
- **Grid queries:** cost consists of traversing **c** cells intersecting the query and checking candidates in those cells. Roughly **O(c + m)**, where **m** is the number of candidates checked; worst case remains **O(n)**.
- **Region quadtree:** if tree depth is **d**, locating a region typically takes **O(d)**, plus the cost of checking candidate points or objects. Depth depends on maximum resolution and split criteria.
- **Grid memory:** dense grids require space proportional to total cells, including empty ones; sparse grids can use hash tables to store only populated cells.

These figures should not be compared in isolation. For instance, a grid can locate a cell in **O(1)** yet still be slow if that cell contains too many points. Likewise, a tree of height **O(log n)** does not guarantee fast neighbor queries if many subregions have nearly equal minimum distances to the query point.

## 7. Which Strategy Should You Choose?

**Prefer a k-d tree** when data consists of points in low dimensions, range or nearest-neighbor queries are needed, and a balanced tree can be built. Median selection helps prevent tree skew. If data updates continuously, weigh rebalancing or rebuilding costs.

**Prefer a uniform grid** when the coordinate domain and desired resolution are known ahead of time, point insertions are frequent, and data density does not vary too wildly. Grids are also useful when grouping data by cell for region-based processing.

**Prefer a region quadtree** when point density varies sharply across space. This structure subdivides dense areas finely while keeping sparse areas coarse, avoiding a tiny global cell size across the entire domain.

**Consider other structures for extended geometry.** Lines, polygons, and regions occupy an area rather than a single coordinate. R-trees and variants like R*-trees organize minimum bounding rectangles across multiple levels. Bounding boxes at the same level can overlap, making an R-tree a hierarchical bounding index rather than a partition into disjoint subcells like a region quadtree. This is often a better choice when searching for intersecting geometries.

Before choosing, answer four questions:

1. Is the data mostly points, or lines, polygons, and regions with extent?
2. Are the queries to optimize range queries, neighbor searches, or intersection checks?
3. Is point distribution uniform or clustered?
4. Is data loaded once and read heavily, or inserted and deleted continuously?

## 8. Invariants to Protect During Implementation

### Boundary Rules and Duplicate Points

A point lying right on a split line must be assigned by a single consistent rule. For example, in a k-d tree, all points equal to the threshold can go to the right branch; in a grid, half-open intervals ensure each point belongs to exactly one cell. If insertion and query rules diverge, the index can miss results.

If multiple points share identical coordinates, comparisons must not cause infinite insertion loops or lose points. Store a list of points at the same location, or use a stable secondary key such as a record ID.

### Region Extent and Completeness

In a region quadtree, the union of the four subregions must equal the parent region exactly, and subregion interiors must not overlap. In a k-d tree, every point in a subtree must continue to satisfy constraints from all ancestor nodes. These are core invariants enabling pruning without losing valid results.

### Objects Spanning Multiple Cells

A point belongs to only one cell under cell-assignment rules. Conversely, a line or polygon can intersect multiple cells. If object references are stored in every intersecting cell, queries must deduplicate seen object IDs or merge results before returning. After retrieving candidates, verify exact geometric relationships to avoid returning objects whose bounding boxes intersect the query while their true geometry does not.

### Coordinate Systems and Distance

Do not assume Euclidean distance on longitude and latitude always reflects true geographic distance. For geographic data, select a coordinate system and distance metric suited to the area and accuracy requirements. If using a planar projection, understand its distortion limits; if using spherical coordinates, distance bounds for pruning must match as well.

### Balance and Updates

Tracking tree height, average points per cell, and empty-cell ratio helps detect when a structure is underperforming. When data distribution shifts, you may need to rebuild a k-d tree, subdivide a quadtree region further, or adjust grid cell size. Updates must preserve the same partitioning rules used by queries.

## 9. Conclusion

Point-based partitioning places boundaries according to the coordinates of data points; k-d trees and point quadtrees are representative examples. Region-based partitioning divides a geometric domain into cells; uniform grids and region quadtrees are common examples. A well-balanced k-d tree adapts to data, uniform grids are simple and fast at mapping points to cells, and region quadtrees adapt to uneven spatial density.

When designing an index, first identify the query types to optimize, data distribution, and update cadence. Then verify partitioning invariants, boundary rules, and memory costs. That is how data-structure selection based on operations and complexity applies to spatial problems.
