# Nearest-Neighbor Search and Pruning with Distance Bounds

> **Chapter:** Spatial Indexes
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Nearest-neighbor search is the problem of finding the data point closest to a query point under a distance metric. If we scan the entire dataset, each query must compute the distance to every point. Spatial indexes such as a KD-tree can reduce the number of points checked by grouping points into **bounding boxes**.

The key technique is **distance-based branch and bound**. For each region, we compute the smallest possible distance from the query point to that region. If this lower bound is already greater than the distance of the current best candidate, the entire branch cannot improve the answer and can be skipped.

This lesson builds reasoning from lower bounds and candidate thresholds, then applies them to finding one nearest neighbor and k nearest neighbors (k-NN). The implementation uses a two-dimensional KD-tree as an example, though the distance-bound principle applies broadly across many spatial indexes within `COMPUTER_SCIENCE_DATA_STRUCTURES`.

In the broader data-structures landscape—from arrays, linked lists, stacks, queues, hash tables, trees, and heaps to graphs—this lesson combines spatial-tree invariants with priority heaps. Choosing a structure still requires weighing both time and space complexity rather than looking only at tree height.

## 1. The Nearest-Neighbor Problem

Given a set of data points `P={p1,p2,...,pn}`, each in d-dimensional space, and a query point `q`. Under distance function `d(q,p)`, nearest neighbor finds `p* = argmin d(q,p)` for `p` in `P`.

The k-NN problem finds the `k` points with the smallest distances. If only the distance to the k-th neighbor is needed, we need the k-th value in the sorted list of distances; if the list itself is needed, rules must specify how to handle tied distances.

### 1.1. Geometric Neighbors Differ from Shortest Paths

In this lesson, "near" is defined by coordinates and a geometric metric such as Euclidean distance. Two points close in coordinate space do not necessarily have a short path between them in a road network or weighted graph. For network path distances, a lower bound compatible with the network metric is required; Euclidean distance cannot simply be substituted automatically.

### 1.2. Why Is Full Scanning Costly?

A linear scan computes distances to all n points, costing `O(nd)` when computing distance in d dimensions. This approach is simple, exact, and useful as a test oracle, yet it can be slow when datasets are large, queries are frequent, and each query needs only a few neighbors.

A spatial index does not change the answer; it organizes data to avoid computing distances for regions guaranteed not to contain better points.

## 2. Bounding Box of a Node

A node in a spatial index represents a subset of points. For two-dimensional data, we can enclose those points in a rectangle:

`B = [xmin,xmax] x [ymin,ymax]`.

In d dimensions, a bounding box is the product of coordinate intervals: `B = [a1,b1] x [a2,b2] x ... x [ad,bd]`.

Mandatory requirement: **every point belonging to the subtree must lie inside the node's bounding box**. The enclosing box may be wider than the actual point set; that weakens the bound without breaking correctness. If a box is too small and omits a descendant point, the distance bound can exceed the true distance and cause incorrect pruning.

### 2.1. Distance from a Point to an Interval Along One Axis

Along one axis, consider query coordinate `q_j` and interval `[a_j,b_j]`. The axial distance to this interval is:

- `delta_j = a_j - q_j` if `q_j < a_j`;
- `delta_j = 0` if `a_j <= q_j <= b_j`;
- `delta_j = q_j - b_j` if `q_j > b_j`.

This can be written compactly as: `delta_j = max(a_j - q_j, 0, q_j - b_j)`. If the query coordinate lies inside the interval, axial distance is 0; if outside, it is the distance to the nearest endpoint.

### 2.2. Euclidean Lower Bound

Under Euclidean distance, the squared distance from q to point p is the sum of squared deviations along each axis. The lower bound from q to box B is:

`LB2_squared(q,B) = delta_1^2 + delta_2^2 + ... + delta_d^2`.

The unsquared distance is the square root of the sum above. In implementations, squared values are commonly used to avoid square roots.

For every point `p` inside the box, `abs(q_j-p_j) >= delta_j` holds on each axis. Squaring and summing across axes shows `distance2(q,p) >= LB2_squared(q,B)`. Thus this is a safe lower bound.

### 2.3. Lower Bound Calculation Example

Query point `q=(2,3)` and bounding box `[5,8] x [1,4]`.

- Along the x-axis, q lies to the left of the box so `delta_x = 5-2 = 3`.
- Along the y-axis, coordinate 3 lies inside `[1,4]` so `delta_y = 0`.

Therefore `LB2_squared = 3^2 + 0^2 = 9`, giving a Euclidean bound of 3. Every point inside the box is at least 3 units from q. If the current best candidate is only 2 units from q, this entire subtree is guaranteed not to contain a better answer.

If q lies inside the box, all deltas are 0 and the lower bound is 0. That does not prove a data point exists right at q; the box is only an enclosing region and may contain empty space.

### 2.4. Lower Bounds for Other Metrics

| Metric | Lower Bound from Point to Box |
|---|---|
| Manhattan (L1) | Sum of axial deltas |
| Euclidean (L2) | Square root of sum of squared deltas |
| Squared Euclidean | Sum of squared deltas |
| Chebyshev (L-infinity) | Maximum delta across all axes |
| Minkowski (Lp), p >= 1 | p-th root of sum of deltas raised to power p |

For weighted Euclidean `sqrt(sum(w_j * (q_j-p_j)^2))`, if all weights are positive then the squared bound is `sum(w_j * delta_j^2)`.

The bound must match the exact query metric. Never compare a Euclidean bound against a Manhattan threshold, or compare squared distances against unsquared distances. For metrics that do not decompose by axis—such as certain Mahalanobis metrics or road-network distances—a separate lower bound must be constructed and proven.

## 3. Lower Bounds, Candidates, and Pruning Thresholds

Pruning relies on comparing two quantities:

- **Region lower bound:** every point in the region is at distance at least `LB(q,B)` from q.
- **Current answer upper bound:** we have already found a real point at distance `D` from q; since it is a valid candidate, the optimal answer cannot be worse than this candidate.

For nearest neighbor, let the current best candidate's distance be `tau`. We can discard region B if:

`LB(q,B) > tau`.

For every point p in the subtree, `distance(q,p) >= LB(q,B) > tau`. We already have a candidate at distance tau, so no point in the subtree can replace it with a better result.

### 3.1. k-NN Uses the Worst Candidate's Threshold

For k-NN, maintain up to k best candidates seen so far. Before reaching k points, there is no useful distance threshold for pruning. Once k points are gathered, let the distance of the worst candidate in the current set be:

`tau = distance(q, worst_candidate)`.

This is the tentative k-th neighbor's distance. If `LB(q,B) > tau`, no point in B can enter the current top-k.

When a better point is found, replace the worst candidate and the threshold tau may shrink. A smaller threshold qualifies more regions for pruning.

### 3.2. Equality and Tie-Breaking Rules

Two requirements must be distinguished:

- If you only need **any k points** in case of equal distances and do not care about ordering among tied points, a tie rule matching that contract can be used.
- If you must retain the tie-break winner deterministically, or return all tied points, you must not discard a region merely because its bound equals the k-th distance.

The general safe rule is to prune only when `LB > tau`. If `LB = tau`, the region may still contain a point at the same distance that wins tie-breaking, or a tied point that must be returned. The Python code below orders results by `(distance_squared, id)` and uses strict inequality so equality cases are never dropped.

If the requirement is to return **all** points tied at the k-th rank, results may exceed k points. One approach is to find the k-th distance threshold first, then collect all points whose distance does not exceed that threshold.

## 4. Two Traversal Strategies: Depth-First and Best-First

Both strategies use the same lower bound; they differ in the order regions are explored.

### 4.1. Depth-First with Closer Branch First

At an internal node:

1. Compute lower bounds to the boxes of both children.
2. Visit the child with the smaller lower bound first to find a good candidate early.
3. Before visiting the remaining child, recompute the threshold from the current candidate set.
4. If that child's lower bound exceeds the new threshold, skip it.

Advantages include using a simple recursion stack with no global priority queue. Visiting the seemingly closer branch first often lowers the threshold early, increasing pruning of remaining branches.

### 4.2. Best-First Using a Priority Queue

Best-first maintains a min-heap of unvisited nodes, prioritizing the node with the smallest lower bound:

1. Push the root into the frontier with key `LB(q,B_root)`.
2. Pop the node with the smallest lower bound.
3. If k candidates have been collected and the smallest lower bound exceeds threshold tau, stop the entire search.
4. If the node is a leaf, compute exact distances to points in the leaf and update the candidate set.
5. If the node is internal, compute lower bounds of its children and push those still capable of improving the result into the frontier.

Because the frontier always pops in increasing order of lower bound, once the smallest node has a bound greater than tau, every remaining node also has a bound greater than tau. Global termination is safe.

Best-first is often helpful when finding the nearest candidate early and using a global threshold. In return, the frontier requires extra memory and each heap push/pop incurs logarithmic cost.

## 5. Pseudocode for Nearest Neighbor and k-NN

### 5.1. Single Nearest Neighbor

```text
NEAREST(root, query):
    if root is NONE:
        return NONE

    best_point = NONE
    best_distance = INFINITY

    frontier = min_priority_queue()
    push(frontier, (lower_bound(query, root.box), root))

    while frontier is not empty:
        (lb, node) = pop_min(frontier)

        if lb > best_distance:
            break

        if node is a leaf:
            for point in node.points:
                d = distance(query, point)
                if d < best_distance:
                    best_distance = d
                    best_point = point
        else:
            for child in node.children:
                child_lb = lower_bound(query, child.box)
                if child_lb <= best_distance:
                    push(frontier, (child_lb, child))

    return best_point
```

The pseudocode assumes a tie policy is defined. If deterministic results by id are desired, compare `(distance, id)` pairs when comparing candidates, and keep the strict inequality pruning rule on the distance bound when the bound does not include tie-break information.

### 5.2. k Nearest Neighbors

```text
K_NEAREST(root, query, k):
    if root is NONE or k <= 0:
        return []

    candidates = max_heap()  # at most k points; top is worst point
    frontier = min_heap()    # top is node with smallest lower bound
    push(frontier, (lower_bound(query, root.box), root))

    while frontier is not empty:
        (lb, node) = pop_min(frontier)

        if size(candidates) == k and lb > worst_distance(candidates):
            break

        if node is a leaf:
            for point in node.points:
                d = distance(query, point)
                if size(candidates) < k:
                    push(candidates, point keyed by d)
                else if point is better than worst(candidates):
                    replace_worst(candidates, point)
        else:
            for child in node.children:
                child_lb = lower_bound(query, child.box)
                if size(candidates) < k or
                   child_lb <= worst_distance(candidates):
                    push(frontier, (child_lb, child))

    return candidates sorted from nearest to farthest
```

The two heaps serve opposite roles:

- Frontier is a min-heap by lower bound: the potentially closest node is processed first.
- Candidates is a max-heap by candidate quality: the worst point in the top-k sits at the top for fast replacement.

If fewer than k valid points exist, the algorithm returns all found points. If the query point itself must be excluded from results, skip the record with the corresponding id before updating candidates.

## 6. Python Implementation: 2D KD-Tree and k-Nearest Search

The following example builds a two-dimensional KD-tree. Each node holds a bounding box enclosing all points in its subtree. Leaf nodes store a group of points; internal nodes store only two child subtrees and a box.

For readability, the build function sorts sublists at each level and splits at the median. This is an illustrative construction method, not the fastest for very large datasets. Each record has the form `(id, x, y)`, and `id` must be unique.

```python
from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush, heapreplace
from itertools import count
from math import sqrt


Point = tuple[int, float, float]
Box = tuple[float, float, float, float]  # xmin, ymin, xmax, ymax


@dataclass
class KDNode:
    bbox: Box
    left: KDNode | None = None
    right: KDNode | None = None
    points: list[Point] | None = None  # Present when this is a leaf


def build_kd_tree(
    points: list[Point],
    leaf_size: int = 8,
) -> KDNode | None:
    if leaf_size < 1:
        raise ValueError("leaf_size must be positive")
    if not points:
        return None

    xs = [point[1] for point in points]
    ys = [point[2] for point in points]
    bbox = (min(xs), min(ys), max(xs), max(ys))

    if len(points) <= leaf_size:
        return KDNode(bbox=bbox, points=list(points))

    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    axis = 0 if width >= height else 1

    ordered = sorted(points, key=lambda point: point[1 + axis])
    middle = len(ordered) // 2

    left = build_kd_tree(ordered[:middle], leaf_size)
    right = build_kd_tree(ordered[middle:], leaf_size)

    return KDNode(bbox=bbox, left=left, right=right)


def bbox_distance2(
    query: tuple[float, float],
    box: Box,
) -> float:
    """Squared Euclidean lower bound from query to rectangle."""
    qx, qy = query
    xmin, ymin, xmax, ymax = box

    dx = max(xmin - qx, 0.0, qx - xmax)
    dy = max(ymin - qy, 0.0, qy - ymax)

    return dx * dx + dy * dy


def knn(
    root: KDNode | None,
    query: tuple[float, float],
    k: int,
    exclude_id: int | None = None,
) -> list[tuple[int, float, float, float]]:
    """
    Return up to k records ordered by (distance, id).
    Returned distances are unsquared Euclidean distances.
    """
    if k <= 0 or root is None:
        return []

    # Min-heap by lower bound; counter avoids comparing two KDNodes on key ties.
    frontier: list[tuple[float, int, KDNode]] = []
    sequence = count()
    heappush(
        frontier,
        (bbox_distance2(query, root.bbox), next(sequence), root),
    )

    # Max-heap simulated with negated keys:
    # (-distance2, -id, id, x, y). Top is the worst candidate.
    candidates: list[tuple[float, int, int, float, float]] = []

    qx, qy = query

    while frontier:
        lower_bound, _, node = heappop(frontier)

        # Frontier is ordered by lower bound; remaining nodes cannot be better.
        if len(candidates) == k and lower_bound > -candidates[0][0]:
            break

        if node.points is not None:
            for point_id, x, y in node.points:
                if point_id == exclude_id:
                    continue

                dx = x - qx
                dy = y - qy
                distance2 = dx * dx + dy * dy
                entry = (-distance2, -point_id, point_id, x, y)

                if len(candidates) < k:
                    heappush(candidates, entry)
                else:
                    worst_key = (-candidates[0][0], -candidates[0][1])
                    if (distance2, point_id) < worst_key:
                        heapreplace(candidates, entry)
        else:
            for child in (node.left, node.right):
                if child is None:
                    continue

                child_bound = bbox_distance2(query, child.bbox)

                if (
                    len(candidates) < k
                    or child_bound <= -candidates[0][0]
                ):
                    heappush(
                        frontier,
                        (child_bound, next(sequence), child),
                    )

    ordered = sorted(candidates, key=lambda item: (-item[0], item[2]))
    return [
        (point_id, x, y, sqrt(-negative_distance2))
        for negative_distance2, _, point_id, x, y in ordered
    ]


records = [
    (10, 0.0, 0.0),
    (11, 1.0, 1.0),
    (12, 2.0, 2.0),
    (13, 5.0, 5.0),
    (14, 1.0, 0.0),
    (15, -1.0, 0.0),
]

index = build_kd_tree(records, leaf_size=2)

nearest_three = knn(index, (0.0, 0.0), k=3)
assert [record[0] for record in nearest_three] == [10, 14, 15]

without_query_point = knn(
    index, (0.0, 0.0), k=2, exclude_id=10
)
assert [record[0] for record in without_query_point] == [14, 15]
```

### 6.1. Understanding the Candidate Heap Structure

Python only provides a min-heap. We store distance and id negated so the item with the largest distance (and largest id on ties) sits at the top. When encountering a new candidate, compare `(distance2, id)` against the worst candidate's pair; replace the top only if the new candidate is better.

Using `distance2` instead of unsquared Euclidean distance preserves order because square root is an increasing function on non-negative numbers. Square roots are needed only when returning results.

### 6.2. Why Does the Pruning Condition Use Strict Greater-Than?

The code uses the condition:

```python
if len(candidates) == k and lower_bound > -candidates[0][0]:
    break
```

If the bound equals the worst candidate's distance, the box may still contain a point at the exact same distance with a smaller id that wins under the `(distance2, id)` ordering. Therefore, prune only when the bound is **strictly greater than** the threshold. This preserves the example's deterministic tie-breaking policy.

### 6.3. Scope of the Implementation

The example is a 2D KD-tree using Euclidean distance. To support other dimensions, generalize the box and bound functions per dimension. To support another metric, replace both the point distance function and the lower bound function so they use the same metric and a proven valid lower bound.

The implementation uses type union syntax `T | None`, available in Python 3.10 and later. For older versions, replace those annotations with `Optional[T]` from the `typing` module.

## 7. Proof That Pruning Does Not Lose Answers

Suppose node N has bounding box B containing all points in its subtree. Let `LB(q,B)` be a valid lower bound, meaning `distance(q,p) >= LB(q,B)` for every point p in N.

### 7.1. Nearest Neighbor

Suppose we already have a candidate p* with distance `tau = distance(q,p*)`. If `LB(q,B) > tau`, then for every point p in N:

`distance(q,p) >= LB(q,B) > tau = distance(q,p*)`.

Every point in N is worse than p*. Hence discarding N cannot discard a better nearest neighbor.

### 7.2. k Nearest Neighbors

Suppose we already have k candidates and the largest distance in the current top-k is tau. If `LB(q,B) > tau`, every point in N has a distance strictly greater than even the k-th candidate's distance. Therefore no point in N can enter the top-k, so discarding N is safe.

If `LB = tau`, the conclusion "cannot enter top-k" no longer holds when tie-breaking or keeping all tied points is required. That is why the general algorithm prefers the strict greater-than condition.

### 7.3. Prerequisites

The proof above holds only if:

- The bounding box contains all points in the subtree.
- The lower bound never exceeds the true distance to any point in the box.
- Point distance and lower bound use the same metric, same units, and same transformation (for example, both squared).
- Threshold tau comes from a real candidate, not an underestimate below the candidate's distance.

If any of these conditions is violated, pruning can wrongly discard valid answers.

## 8. Complexity and Practical Effectiveness

Let v be the number of visited nodes, p be the number of actual points checked, and k be the number of neighbors to keep.

| Component | Cost |
|---|---|
| Computing lower bound for a box in d dimensions | `O(d)` |
| Updating max-heap of k candidates | `O(log(k+1))` per checked point |
| Best-first frontier push/pop | `O(log(v+1))` per enqueued/dequeued node |
| Index space | `O(n)` |
| Candidates space | `O(k)` |
| Frontier space | Up to `O(v)` queued nodes |

With best-first, the query phase can be described as `O(v log(v+1) + p log(k+1) + k log(k+1))`, covering the frontier, candidate updates, and sorting at most k final results. This describes cost in terms of nodes and points actually visited, not a guarantee that v is always small.

Balanced trees and well-structured data often prune many branches in low dimensions. However, the worst case may still visit every node and check every point—no better than a full scan—and the priority queue adds heap overhead. If v and p are both on the order of n, best-first can cost `O(n log n + n log k)`.

### 8.1. Build Cost of the Illustrative KD-Tree

The build function in the example re-sorts each subset at every level. With this simple approach, the time bound is roughly `O(n log^2 n)` in the balanced case: each level incurs around `O(n log n)` total sorting work across `O(log n)` levels.

Median splitting via selection/in-place partitioning can lower expected build time to `O(n log n)` and reduce temporary list allocations. Thus, the illustrative code prioritizes readability over peak build performance.

Do not infer from a tree's logarithmic height that every nearest-neighbor query is logarithmic. Height bounds only a single path; a query may still have to explore many branches if bounding boxes have close lower bounds.

### 8.2. Dimensionality Affects Pruning Ability

As dimensionality increases, bounding boxes tend to contain more empty space and lower bounds from q to boxes become less discriminating. Many branches have lower bounds below the threshold and cannot be pruned. This is a manifestation of the *curse of dimensionality*.

In high dimensions, it may be necessary to compare KD-trees with linear scans, approximate nearest-neighbor indexes, or dimensionality reduction methods. Decisions should rely on actual data and workloads, not solely on theoretical balanced-tree complexity.

## 9. Common Mistakes and How to Avoid Them

| Mistake | Why It Is Dangerous | How to Handle |
|---|---|---|
| Bounding box fails to contain all descendant points | Lower bound can be artificially high and prune away answers | Maintain boxes covering the entire subtree |
| Using distance from q to box center as lower bound | Box center is not the nearest point in the box | Use distance to each coordinate interval |
| Pruning on `LB >= tau` without considering ties | May drop tied points that win tie-breaking | Use `LB > tau` when general safety is required |
| Comparing squared distance with unsquared tau | Two quantities have different scales | Square both or take square roots for both |
| Lower bound and distance use different metrics | Lower bound guarantee breaks | Use the same metric and prove the bound |
| Pruning by worst candidate before collecting k candidates | No valid k-th threshold exists yet | Use tau only after the heap has k items |
| Stale boxes after updating data | Box may no longer enclose descendant points | Update ancestor boxes or rebuild |
| Looking only at tree height to conclude `O(log n)` queries | Queries can visit nearly the whole tree | Measure visited nodes and checked points |
| Confusing geometric neighbors with shortest paths | Euclidean distance does not reflect network obstacles | Use path metric and lower bound for routing |

### 9.1. Data Updates Must Keep Boxes Valid

If a point is moved or inserted into the tree, bounding boxes of ancestor nodes must be expanded so they still enclose all descendant points. When deleting a point, boxes can be kept wider (still safe, though with weaker bounds) or recomputed tightly. If a box fails to cover a descendant point, all pruning proofs relying on that box become invalid.

### 9.2. Floating-Point Precision

With floating-point coordinates, distance calculations can suffer rounding errors. Use consistent computation for bounds and point distances; avoid rounding bounds upward or thresholds downward in ways that can overstate the bound. In high-reliability systems, interval arithmetic or a conservative error margin can keep the bound from exceeding true distance.

## 10. Choosing a Nearest-Neighbor Search Design by Requirements

| Requirement | Decision Needed |
|---|---|
| Single neighbor only | Maintain one best candidate and one threshold tau |
| k neighbors | Maintain a max-heap of up to k candidates |
| Want closest results found early | Consider best-first ordered by lower bound |
| Want minimal auxiliary structures and simple code | Consider depth-first, visiting closer branch first |
| Need deterministic results on distance ties | Define tie-breaking, e.g., by id |
| Need all points tied at the k-th rank | Find the k-th threshold, then collect all points within that threshold |
| High-dimensional or difficult distributions | Measure visited nodes; compare with scan or ANN |

Before selecting an index, clarify the metric, dimensionality, data size, update frequency, and tie policy. An index is effective only when its bounds are tight enough to prune many regions.

## 11. Practice Exercises and Hints

**Exercise 1 — Computing Distance to a Box.** Point q=(2,3), box `[5,8] x [1,4]`. Compute `delta_x,delta_y` and the Euclidean bound.

*Hint:* `delta_x=3`, `delta_y=0`, bound is 3.

**Exercise 2 — Point Inside a Box.** If q=(6,2) lies inside the box in Exercise 1, what is the lower bound? Does that prove a data point exists at q?

*Hint:* Bound is 0; no, the box is only an enclosing region and may contain empty space.

**Exercise 3 — L1 Bound.** Given `delta=(3,0,2)`, what is the Manhattan lower bound?

*Hint:* `3+0+2=5`.

**Exercise 4 — Nearest Pruning Condition.** The current candidate is 4 units from q. A box has lower bound 4.5. Can it be pruned?

*Hint:* Yes, because the bound exceeds the threshold.

**Exercise 5 — Equality Case.** If a lower bound equals the k-th threshold and tie-breaking by id is required, can the node be pruned immediately?

*Hint:* Not unless the box already excludes better ids; it could contain a tied point with a better id.

**Exercise 6 — Fewer Than k Candidates.** Why can the worst candidate's distance not be used as a top-k threshold before k candidates are found?

*Hint:* No k-th candidate exists yet; unvisited regions may still contain points needed to fill the result.

**Exercise 7 — Proving the Lower Bound.** Prove that for every point p in a box, `abs(q_j-p_j) >= delta_j` on each axis.

*Hint:* Consider the three cases where q lies to the left of, inside, or to the right of the coordinate interval.

**Exercise 8 — Best-First Early Stop.** Why can the entire search stop once the smallest lower bound in the frontier exceeds tau?

*Hint:* Every remaining node has a lower bound at least as large as the smallest key just popped.

**Exercise 9 — Max-Heap and Min-Heap.** Why does k-NN use a max-heap for candidates but a min-heap for the frontier?

*Hint:* We need quick access to the worst candidate to replace it, while visiting regions with the lowest bounds first.

**Exercise 10 — Squared Distance.** Why can squared Euclidean distance be used during top-k search?

*Hint:* Squaring is an increasing function on non-negative distances, so order is preserved; use squared values consistently for both bounds and thresholds.

**Exercise 11 — Wrong Bounding Box.** If a descendant point falls outside a box after an update without expanding the box, what can happen?

*Hint:* The lower bound is no longer guaranteed; the branch containing the nearest point may be wrongly pruned.

**Exercise 12 — High Dimensionality.** Why can a KD-tree become ineffective as dimensionality rises?

*Hint:* Boxes contain lots of empty space, lower bounds become weak, and few branches get pruned.

**Exercise 13 — Network Metric.** Why is Euclidean distance to a box not automatically a useful lower bound for path distance?

*Hint:* A relationship between coordinate metric and path cost must be proven; obstacles and weights can alter the relationship.

**Exercise 14 — Reference Testing.** How can you verify k-NN results of an index on a small dataset?

*Hint:* Compare against computing distances to all points and sorting by the same `(distance, id)` pair.

**Exercise 15 — Returning All Ties.** If five points share the same distance at the k-th rank, yet only k neighbors are requested, can fewer than five tied points be returned?

*Hint:* Yes if the contract allows picking any k points; if all tied points are required, all must be returned and the result may exceed k.

---

**Key Takeaways:** Every bounding box must enclose all points in its subtree. Distance from q to a box produces a lower bound never greater than the distance from q to any point in the region. Maintain real candidates to establish upper bound tau; if a lower bound exceeds the threshold, the entire branch can be pruned. For k-NN, a max-heap retains the k best candidates while a frontier min-heap prioritizes regions with the smallest lower bounds. Use strict greater-than when tie-breaking must be preserved; keep metrics, units, and bounding boxes consistent. Pruning can dramatically reduce checked points in low dimensions, though the worst case may still visit the entire dataset.
