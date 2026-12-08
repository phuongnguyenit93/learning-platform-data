# Skewed Data, Dynamic Updates, and Spatial Index Degradation

## 1. Why Can Spatial Indexes Slow Down Over Time?

Spatial indexes organize points, rectangles, or multi-dimensional objects to avoid scanning all data during searches. A box query might ask for points inside a map region; a nearest-neighbor query might ask for places closest to a coordinate; an intersection query might find geometries crossing a region.

When data is fairly uniformly distributed and changes little, KD-trees, quadtrees, or R-trees usually prune away many irrelevant regions. However, real-world data is rarely uniform:

- Points cluster densely in a city and thinly in rural areas.
- A few areas hold most of the objects.
- Many points share identical coordinates or lie along a line.
- Data is added over time along one geographic direction.
- Objects move, get deleted, or change size.
- Queries increasingly concentrate on a region different from the one assumed when designing the index.

Those changes can unbalance trees, bloat bounding boxes, increase branch overlap, or accumulate deleted records. Consequently, queries must visit more nodes and inspect more candidates even though the number of returned results stays unchanged.

This is the topic of **skew, dynamic updates, and index degradation**. This lesson belongs to the **Spatial Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will examine causes of degradation in KD-trees, quadtrees, and R-trees; select suitable metrics; and apply rebalancing, rebuilding, update buffering, and metadata maintenance to keep performance stable.

**After this lesson, you will be able to:**

1. Distinguish data-distribution skew, workload skew, and update-induced degradation.
2. Explain why KD-trees, quadtrees, and R-trees react differently to skewed data.
3. Recognize signs of unbalanced trees, overlapping bounding regions, and overly wide metadata.
4. Distinguish performance degradation from correctness bugs.
5. Choose strategies among full rebuild, partial rebuild, reinsertion, and compaction.
6. Design monitoring metrics based on node visits, candidate count, overlap, and tombstone ratio.
7. Select structures or update policies suited to real workloads.

## 2. Three Types of Skew to Distinguish

The word "skew" is often used for several distinct phenomena. Before fixing an index, identify the exact type of skew.

### 2.1. Spatial Distribution Skew

This occurs when object density varies substantially across regions.

Example:

```text
Region A: 80,000 points in a small cell
Region B: 15,000 points spread over a large area
Region C:  5,000 points scattered sparsely

Total: 100,000 points
```

Uniform space partitioning can create many empty cells in sparse areas and a few severely crowded cells in dense areas. Even if an index splits by point count, region geometry and query size still affect partition quality.

### 2.2. Attribute or Shape Skew

Even when point counts appear uniform, data geometry can be adverse:

- All points lie nearly on a straight line.
- Data forms a very long, narrow strip.
- Rectangles are elongated along one axis.
- Many objects have large, overlapping bounding boxes.
- One dimension has very few distinct values.

In axis-aligned partitioning trees, data concentrated on a line can render some splits unable to separate points. In R-trees, large bounding boxes can overlap many branches.

### 2.3. Workload Skew

A workload is the actual stream of queries and updates the system receives. Workloads can also be skewed:

- 90% of queries focus on one small area.
- Nearest-neighbor queries frequently originate from an urban center.
- Rectangular queries are very wide, nearly covering the entire dataset.
- Some objects update continuously while the rest remain almost static.
- Queries ask to list many results rather than merely counting or checking existence.

An index can be balanced by node count yet still perform poorly on the workload. For instance, heavily queried areas may traverse many branches or sit under heavy MBR overlap.

### 2.4. Degradation from Update History

Dynamic indexes can grow inefficient over time:

- Sequential point insertions skew trees.
- Object insertions cause node bounding boxes to grow wider and wider.
- Lazy deletions leave behind tombstones or inactive entries.
- Object moves are executed as delete-plus-insert without shrinking bounding boxes.
- Repartitioning fails to keep up with shifting distributions.

This explains the difference between an index freshly built from a current snapshot and an index that has absorbed millions of mutations.

## 3. What Does Performance Degradation Look Like?

An index can continue returning correct answers while doing far more work.

For example, a box query returning 40 points:

| Metric | When Index Is Healthy | After Updates Accumulate |
| --- | ---: | ---: |
| Nodes visited | 120 | 4,800 |
| Candidates checked exactly | 65 | 2,900 |
| Final results | 40 | 40 |
| p95 latency | 3 ms | 42 ms |

The result count is unchanged, yet the index must expand many more branches and check many more objects.

### 3.1. Node Visits

Node visits is the number of nodes or node pages a query must read. A healthy index usually discards many irrelevant regions early.

If node visits surge while result counts remain similar, pruning effectiveness is degrading.

### 3.2. Candidate Count

Candidate count is the number of objects the index passes to exact geometric checks. An object whose MBR intersects the query may not actually intersect it geometrically.

A high candidate count with a small true result count indicates overly wide or heavily overlapping bounding boxes.

### 3.3. Selectivity

Selectivity describes the fraction of data matching a query. You can use:

\[
selectivity=\frac{\text{result count}}{\text{total objects}}.
\]

Do not compare node visits across two queries with vastly different selectivities without normalizing. A query covering 50% of a map naturally processes more data than one covering 0.01%.

### 3.4. Latency Alone Is Not Enough to Diagnose

Query latency also depends on caches, I/O, CPU load, network, and payload size. Track latency alongside node visits, candidate counts, and result counts to tell whether the bottleneck lies in index structure or execution environment.

## 4. How Skewed Data Affects KD-Trees

KD-trees partition space axis by axis. Each node typically selects a coordinate as a splitting plane and routes points to two sides.

For example, in 2D:

- First level splits along x.
- Next level splits along y.
- Deeper levels alternate axes or pick axes by another rule.

### 4.1. Domain-Midpoint Splitting Can Create Empty Branches

Suppose the x-domain spans from 0 to 1,000, yet 99% of points lie in x between 0 and 10. Splitting at midpoint 500 puts almost every point on one side.

Continuing to split by geometric midpoint may leave many levels failing to divide point counts evenly. The tree can still grow deep or end up with nearly empty regions opposite an overcrowded region.

### 4.2. Median Splitting Balances Counts

One option is picking the median coordinate among points at the node. This typically balances point counts on both sides much better:

- Subtrees contain similar numbers of points.
- Median-built tree height is usually around O(log n).
- Queries have a better chance of visiting fewer nodes than in a count-skewed tree.

However, count balance does not guarantee optimal geometry. If many points share the same coordinate, the median may cut through a co-located group. Tie-breaking rules or leaf buckets are needed.

If a co-located group is split by a secondary ID to keep counts balanced, both sides still lie on the same geometric plane. A query whose boundary crosses that split coordinate must visit both sides, unless the implementation stores buckets or uses a geometric partition rule guaranteed not to drop points. Tie-breaking only sets storage order; it creates no spatial separation between co-located points.

### 4.3. Height Balance Is Not Enough

A KD-tree of height O(log n) can still query poorly if:

- Bounding regions of many nodes intersect the query region.
- Splitting planes cut through regions hosting most frequent queries.
- Data clusters along partition boundaries.
- Queries are very wide or have unfavorable shapes.

Therefore, evaluate both height and actual visited node counts.

### 4.4. Choosing the Split Axis

Common heuristics:

- Cycle axes x, y, z.
- Pick the axis with the largest spread inside the node.
- Pick the axis with the largest variance.
- Choose the median along the selected axis.

Picking the axis with the largest spread avoids splitting along a nearly invariant dimension. However, variance and spread are sensitive to outliers; one distant point can cause the same axis to be chosen repeatedly.

## 5. How Skewed Data Affects Quadtrees

A quadtree splits each cell into four subcells. In 2D, a cell is divided into four quadrants along two axes.

### 5.1. Dense Clusters Create High Depth

If many points gather in a tiny region, the quadtree keeps subdividing the cell containing the cluster until:

- Each cell holds at most the allowed number of points.
- Maximum depth is reached.
- Minimum cell size is reached.

Without a depth limit and with duplicate coordinates, splitting could continue forever without ever separating the points.

### 5.2. Duplicate-Coordinate Points

Suppose 10,000 records share coordinates (x,y). Cell splitting cannot separate them into different spatial regions. The structure needs a policy:

- Store multiple records in the same leaf bucket.
- Cap depth and allow leaves to exceed capacity.
- Use IDs to distinguish records without pretending their coordinates differ.

Never split infinitely just to satisfy capacity when data cannot be separated spatially.

### 5.3. Domain Size and Resolution

Quadtrees usually start from a root bounding square or rectangle. If the root domain is far wider than the actual data area, many top levels may do little useful work. If the domain is too narrow, points arriving outside the domain force expanding the root or rebuilding.

A fixed domain also requires exact boundary rules to avoid putting a point in two cells or losing it.

A common convention closes subcells on left/bottom edges and leaves right/top edges open; outermost cells can include the root's right/top borders. What matters is assigning every boundary point to exactly one cell under the same rule during insertion, querying, and rebuilding.

## 6. How Skewed Data Affects R-Trees

R-trees store objects or MBRs (*Minimum Bounding Rectangles*) inside nodes. Each internal node has an MBR enclosing its child MBRs.

Spatial queries check MBRs first. If an MBR does not intersect the query, the entire subtree can be skipped. If the MBR intersects the query, the system must descend further or check objects.

### 6.1. Overlapping MBRs Increase Visited Branches

If MBRs of multiple child nodes overlap, a query can intersect several branches simultaneously. The R-tree must then visit multiple subtrees even when few objects actually match the query.

Example:

```text
      +----------------------+
      |        MBR A         |
      |     +-----------+    |
      |     |   MBR B   |    |
      |  +--+-----------+--+ |
      |  |      MBR C      | |
      +--+-----------------+-+

A query passing through the overlap region may
have to expand A, B, and C.
```

### 6.2. Adverse Insertion Order

An R-tree usually picks the child node whose MBR grows least in area when inserting an object. If data arrives in an unfavorable spatial order, MBRs can bloat and overlap increasingly.

When a node fills, the split policy determines how entries are distributed across the new nodes. A split that only balances entry counts while creating large overlapping MBRs can worsen query performance.

### 6.3. Elongated Geometries and Large MBRs

Long, thin, or complex-shaped objects can have MBRs much larger than their true areas. Large MBRs intersect queries more often, raising false positives.

For complex geometries, indexes typically use MBRs for coarse filtering and then run exact intersection checks on true shapes.

### 6.4. R*-Trees and Split Heuristics

Variants like R*-trees incorporate margin, overlap, and area criteria to improve partition quality. Some policies also reinsert certain entries on overflow to reduce poor groupings.

These heuristics lower degradation risk but do not completely eliminate the impact of skewed data, shifting workloads, or prolonged updates.

## 7. How Do Dynamic Updates Degrade an Index?

An index rebuilt from all current data can have a markedly different structure than one that has absorbed updates over time.

### 7.1. Incremental Insertions

If a structure inserts each point down a branch via local decisions, a patterned arrival sequence can tilt the tree to one side.

In a simple dynamic KD-tree, sequential insertions along coordinate order can create deep branches. In an R-tree, continuous insertions in one region can bloat ancestor MBRs and raise overlap.

### 7.2. Lazy Deletion and Tombstones

Some systems mark an entry as deleted instead of immediately removing it from the node. This is a tombstone.

Advantages:

- Fast deletions.
- Little immediate tree restructuring at delete time.
- Can support snapshots or update synchronization.

Disadvantages:

- Queries still read nodes holding dead entries.
- Leaf buckets can fill up with inactive data.
- Count metadata and MBRs may reflect stale data.

Tombstones must be tracked separately in statistics and removed during a compaction/rebuild pass.

### 7.3. Overly Wide MBRs After Deletion

When deleting an object with an extreme coordinate in a node, the node's MBR may retain the old boundary if the system does not recompute it.

An MBR wider than actual contents still preserves intersection query correctness: it may produce false positives, without losing valid objects. However, it weakens pruning.

Conversely, if an MBR is smaller than the region actually containing objects, queries can skip a branch that should have been visited. That is a correctness bug, not merely a performance issue.

### 7.4. Moving Objects

Moving an object from an old location to a new location usually amounts to:

1. Deleting or marking the old record deleted.
2. Inserting the new record.
3. Updating relevant MBRs, splits, or merges.

If coordinates are simply mutated in place without updating the path and ancestor MBRs, the object may sit in the wrong region of the index and be missed by queries.

## 8. Which Metrics Measure Degradation?

There is no single threshold valid for every index type. Save a baseline right after bulk-loading and compare over time.

| Metric | Meaning | Notable Warning Sign |
| --- | --- | --- |
| Tree height | Maximum depth | Grows rapidly relative to log of node count |
| Leaf occupancy | Entries per leaf | Too many nearly empty or overloaded leaves |
| Node visits/query | Nodes read | Rises within the same query group |
| Candidate/result ratio | Candidates divided by results | Jumps sharply, many false positives |
| MBR overlap | Intersection among bounding boxes | Many nodes expanded together |
| MBR enlargement | Bounding box bloat | Bounding boxes grow steadily after updates |
| Tombstone ratio | Share of deleted entries | Climbs and occupies leaf space |
| Update cost | Insert/delete cost | Splits, reinsertions, or rebalances spike |
| Query p95/p99 | Tail latency | Certain queries turn unusually slow |

### 8.1. Measuring by Query Group

Group queries by:

- Query region size.
- Geographic area.
- Query type: range, intersection, nearest neighbor.
- Selectivity or result count.
- Object group and geometric size.

Comparing node visits and candidate counts within the same group reveals structural degradation far more clearly than averaging across all queries.

### 8.2. Candidate/Result Ratio

If a query returns k objects after checking c candidates, you can track:

\[
candidateRatio=\frac{c}{\max(1,k)}.
\]

When k equals 0, this ratio follows an operational convention; track candidate counts of empty-result queries separately. A high ratio can stem from wide MBRs or queries crossing many overlapping regions.

### 8.3. Normalizing by Data Size

Absolute node visits can rise simply because data grows. Also track:

\[
visitsPerQuery=\frac{\text{node visits}}{\text{query count}}
\]

and compare against object counts, result counts, selectivity, and baselines on the same workload.

## 9. Rebuilding the Entire Index

A **rebuild** constructs a new index from active objects, typically via bulk loading or a balanced construction algorithm.

General workflow:

```text
1. Take a snapshot of active data.
2. Build a new index from the snapshot.
3. Record updates arriving during the build.
4. Apply missing updates to the new index.
5. Switch queries to the new index consistently.
6. Free the old index once no readers remain.
```

Rebuilding helps:

- Remove tombstones.
- Shrink MBRs tightly.
- Recompute splits for the new distribution.
- Restore tree balance.
- Order data spatially to improve locality.

### 9.1. Rebuild Cost

Rebuilding requires reading all N objects and allocating the new structure. Time depends on index type and bulk-load algorithm:

- Median-based KD-trees typically take around O(N log N) with efficient builds; re-sorting at every level can take O(N log² N).
- Quadtrees depend on depth, bucketing, and point distribution.
- R-tree bulk loading typically sorts or packs objects spatially; cost depends on packing algorithm and page count.

Beyond CPU time, sufficient temporary memory is needed to hold both old and new indexes simultaneously, or a staged migration plan is required.

### 9.2. Rebuilding Is Not Always Worth It

If the index still exhibits low node visits and queries meet SLAs, rebuilding can waste I/O and CPU needlessly. Rebuild only when metrics show significant degradation or a major workload shift.

## 10. Partial Tree Rebuilding

Instead of rebuilding everything, a single subtree can be rebuilt when that region becomes unbalanced or accumulates tombstones.

Workflow:

1. Select the degraded subtree.
2. Collect active entries within that subtree.
3. Rebuild the subtree from current data.
4. Attach the new subtree back to the parent.
5. Recompute metadata for ancestors up to the root.

### 10.1. When Does Partial Rebuild Fit?

- One area sees heavy update density.
- One KD-tree branch has abnormal height.
- A group of quadtree leaves is subdivided excessively deep.
- One R-tree region has high overlap.

### 10.2. Limitations

If data is skewed globally or the root bounding region is outdated, rebuilding one branch may merely shift the problem elsewhere. Evaluate both the chosen branch and its ancestor nodes.

## 11. Rebalancing and Structure-Specific Policies

### 11.1. KD-Tree

Strategies:

- Rebuild subtrees when height or node visits exceed thresholds.
- Split by median to balance point counts.
- Select axes by spread or variance.
- Use bucket leaves to hold nearby or co-located points.
- Rebuild the entire tree when multiple branches degrade together.

For dynamic KD-trees, use variants with periodic rebalancing or log-structured designs composed of multiple small static trees. Choose an implementation with matching guarantees; never assume a naive insertion KD-tree preserves O(log n) automatically.

### 11.2. Quadtree

Strategies:

- Set leaf capacity.
- Set max depth and min cell size.
- Use buckets for duplicate-coordinate points.
- Merge four child cells when total entries drop below a threshold.
- Expand the root under consistent rules when out-of-domain points arrive.
- Rebuild if the data domain shifts substantially.

Leaf merging avoids keeping empty levels around after data deletions.

### 11.3. R-Tree

Strategies:

- Choose children based on area/overlap enlargement.
- Choose splits accounting for margin, area, and overlap.
- Reinsert entries on overflow when the variant supports it.
- Condense the tree after deletion: evict underfull nodes and reinsert remaining entries.
- Bulk-load again when MBR overlap or candidate count climbs clearly.

R-trees come with many variants and split policies. Avoid attributing a single split formula to every implementation.

## 12. Compaction and Tombstone Cleanup

If the system uses lazy deletion, a cleanup process is needed:

1. Count active entries and tombstones in each leaf.
2. Select leaves with high tombstone ratios.
3. Create new leaves holding only active entries.
4. Recompute bounding boxes from active entries.
5. Replace old leaves and update ancestor metadata.

A policy can define a threshold:

\[
deadRatio=\frac{deletedEntries}{totalEntries}.
\]

When `deadRatio` exceeds the threshold, queue the leaf for compaction. Tune the threshold based on node size, update rate, and I/O budget.

If immediate physical deletion is already cheap and does not disrupt the workload, do not introduce tombstones only to clean them up later.

## 13. Update Buffers and Static Base Indexes

Another approach keeps a largely static base index alongside a small delta region for recent updates:

```text
                 Query
                   |
          +--------+--------+
          |                 |
     Base index         Delta index
      (static)            (small)
          |                 |
          +--------+--------+
                   |
          merge / deduplicate
                   |
             final results
```

Workflow:

1. The base index holds a large bulk-loaded snapshot.
2. New insertions go into the delta index.
3. Deletions or updates are recorded in a change log/tombstone set by ID.
4. Queries hit both base and delta.
5. Filter out deleted or superseded results.
6. When the delta grows large enough, merge data and rebuild the base.

### 13.1. Advantages

- The base index retains bulk-loading quality.
- New updates do not trigger immediate global restructuring.
- Many updates can be batched into one compaction pass.

### 13.2. Disadvantages

- Every query must merge multiple sources.
- Deduplication and deletions must be handled consistently.
- An overly large delta slows down queries.
- Snapshot/version mechanisms are needed to avoid mixing data from two points in time.

This is a trade-off between update cost and query cost.

## 14. Deciding When to Rebuild

Never trigger rebuilds from a single fixed number ignoring workload. A sound policy combines multiple signals:

- Height exceeds expected bounds.
- Node visits/query rise relative to baseline.
- Candidate/result ratio increases.
- MBR overlap increases.
- Tombstone ratio exceeds threshold.
- p95/p99 latency breaches SLA.
- Number of updates since the last rebuild is large enough.

### 14.1. Illustrative Monitoring Thresholds

The values below are examples for dashboard design, not universal thresholds for all systems:

| Signal | Example Alert Condition |
| --- | --- |
| KD-tree height | Greater than 2.5 × log2(N+1) |
| Tombstone ratio | Over 25% across many leaves |
| Node visits | 2× baseline within the same query group |
| Candidate/result | 3× higher at comparable selectivity |
| Query p95 | Exceeds SLA continuously over an observation window |

Require signals to persist across multiple measurement windows or combine at least two metrics to avoid rebuilding on brief load spikes.

### 14.2. Policy Pseudocode

```python
def should_rebuild(stats, baseline, limits):
    degraded_queries = (
        stats.node_visits_per_query
        > baseline.node_visits_per_query * limits.visits_factor
    )
    poor_candidates = (
        stats.candidate_ratio
        > baseline.candidate_ratio * limits.candidate_factor
    )
    too_many_dead = stats.tombstone_ratio > limits.max_tombstone_ratio
    too_slow = stats.query_p95_ms > limits.query_p95_ms

    # Heuristic only: combine signals rather than relying on one number.
    return (
        (degraded_queries and poor_candidates)
        or (too_many_dead and too_slow)
    )
```

In production systems, add sustain durations, rebuild rate limits, and resource capacity checks before starting.

## 15. Rebuilding Safely While Queries Are Running

For online services, queries cannot be arbitrarily halted during an index rebuild.

A common approach:

1. Capture a version or snapshot at time T.
2. Build the new index from snapshot T.
3. During the build, record all incoming updates in an ordered log.
4. Replay the log onto the new index.
5. Briefly pause or synchronize at a version cutover point.
6. Atomically swap the active index pointer to the new index.
7. Free the old index only after all queries currently using it finish.

### 15.1. Guaranteeing No Lost Updates

If updates arriving after snapshot T are skipped, the new index can miss newly inserted objects or still contain deleted ones. Hence, the update log and versioning are part of correctness, not just operational detail.

### 15.2. Two Index Versions Coexisting

During rebuilding, memory may need to hold:

- The old index serving queries.
- The snapshot or input data.
- The new index under construction.
- The delta log.

Estimate peak memory and I/O before deploying. If resources are insufficient, consider partial rebuilds or partitioned builds.

## 16. Choosing a Structure by Update Rate

| Data / Workload Characteristics | Options to Consider |
| --- | --- |
| Static, stable distribution, point/range queries | KD-tree or packed R-tree |
| Fixed domain grid, varying densities | Quadtree with buckets and max depth |
| Rectangles / geometries with extent | R-tree or R*-tree |
| Large dataset, batched updates | Static base + delta index + periodic rebuild |
| Continuous insertions/deletions | Dynamic R-tree or dynamic index with verified maintenance |
| Many duplicate-coordinate points | Coordinate buckets or bounded leaf overflow |
| Distribution shifts sharply over time | Periodic rebuild or adaptive partitioning |

No structure always wins. Measure on representative data and queries, including worst-case scenarios.

## 17. Correctness Must Be Preserved Across All Maintenance Strategies

Performance optimization must never drop valid results.

Key invariants:

1. Every active object appears the exact number of times dictated by the storage model.
2. Every object is assigned to the region or node consistent with index rules.
3. Node MBRs must enclose all active objects or child MBRs.
4. Bounding regions of KD-trees/quadtrees must match partitioning rules.
5. Tombstones must never be returned as active objects.
6. Update and delete records must be applied at the right version.
7. After splits, merges, reinsertions, or rebuilds, all parent/child pointers and metadata must be consistent.

### 17.1. Wide MBRs vs. Missing Coverage

- An MBR wider than necessary: usually still correct, though it creates false positives and wastes time.
- An MBR smaller than the true region: can cause false negatives when queries skip a branch containing objects.

This is the critical line between performance degradation and data corruption.

### 17.2. Post-Rebuild Verification

Verify by:

- Counting active objects before and after rebuild.
- Comparing checksums or ID sets.
- Running sample queries against both old and new indexes.
- Comparing exact results, not just latency.
- Checking that MBRs enclose all child entries.

In test environments, compare index queries against brute-force scans on a small dataset to catch false negatives.

## 18. Real-World Example: A City Place Index

Suppose a service stores 500,000 places:

- 420,000 places in the urban area.
- 60,000 places in the suburbs.
- 20,000 places scattered in outlying areas.

Initially, the system bulk-loads a median-split KD-tree. Later, the application continuously adds new places in the urban area and deletes closed businesses.

After several months:

- Several leaves in the central area accumulate many tombstones.
- A few branches receive most of the new points.
- Queries in the central region visit far more leaves.
- Result arrays still contain only a few dozen places.

### 18.1. Diagnosis

Tracking urban queries separately:

- Node visits rose 2.8× compared to baseline.
- Candidate count rose 3.4×.
- Tombstone ratio in central leaves reached 31%.
- p95 latency climbed even though median result count remained flat.

These signals show index degradation from updates, not merely growth in total place count.

### 18.2. Remediation

1. Compact leaves with high tombstone ratios.
2. Rebuild central subtrees with abnormal node visits.
3. If many regions degrade together, bulk-load the entire KD-tree by median again.
4. During rebuild, record new updates in a delta log.
5. After switching indexes, continue monitoring node visits and candidate counts by region.

### 18.3. Post-Maintenance Evaluation

Do not check only p95. Confirm:

- Active place ID counts match before and after.
- Sample query results match identically.
- Node visits and candidate counts return near baseline.
- No queries miss results due to invalid bounding regions.

## 19. Common Mistakes

### Mistake 1 — Assuming a height-balanced tree guarantees fast queries

Height is only one factor. MBR overlap, bounding regions, and query shape still determine node visits.

### Mistake 2 — Splitting by median without handling duplicate coordinates

The median may fall inside a group of co-located points. Tie-break by ID or use buckets to avoid artificial splits.

### Mistake 3 — Splitting a quadtree infinitely

Duplicate-coordinate points cannot be separated by cell division. Max depth, min cell size, or bucket overflow is required.

### Mistake 4 — Balancing only entry counts in an R-tree

Two nodes with equal entry counts can still have huge overlapping MBRs. Consider overlap, area, and margin as well.

### Mistake 5 — Deleting entries without shrinking MBRs

Stale wider MBRs remain correct but force queries into extra branches. Plan recomputation, condense, or rebuild.

### Mistake 6 — Shrinking MBRs incorrectly

If an MBR fails to cover active objects, queries can miss results. Correctness must take precedence.

### Mistake 7 — Triggering rebuilds from latency alone

Latency is affected by machine load and I/O. Combine node visits, candidate count, selectivity, and tombstone ratio.

### Mistake 8 — Rebuilding continuously

Rebuilds consume heavy resources. Use thresholds with hysteresis, sustain windows, and rate limits.

### Mistake 9 — Ignoring updates during a rebuild

The new index may drop new items or retain deleted ones. Snapshots, change logs, and version synchronization are required.

### Mistake 10 — Choosing a structure solely from uniform-data benchmarks

Benchmarks must include dense clusters, outliers, duplicate points, elongated objects, updates over time, and realistic regional queries.

## 20. Self-Check Exercises

**Exercise 1 — Distinguishing skew.** State the difference between spatial distribution skew and workload skew.

**Exercise 2 — KD-tree.** Why can domain-midpoint splitting put nearly all points into one branch?

**Exercise 3 — Median.** What does median splitting improve, and what does it not guarantee?

**Exercise 4 — Quadtree.** What happens if many points share coordinates in a quadtree with no depth limit?

**Exercise 5 — R-tree.** Why do overlapping MBRs force queries to visit multiple branches?

**Exercise 6 — Lazy deletion.** In what ways do tombstones increase query costs?

**Exercise 7 — MBR.** Why can an overly wide MBR remain correct while an overly small MBR can produce wrong results?

**Exercise 8 — Metrics.** Name three metrics worth tracking besides latency.

**Exercise 9 — Rebuild.** Why is a change log needed when building a new index from a snapshot while the service still accepts updates?

**Exercise 10 — Partial rebuild.** When can rebuilding a subtree be more effective than rebuilding the entire tree?

**Exercise 11 — Base + delta.** Give two benefits and two costs of a static base index paired with a delta index.

**Exercise 12 — Structure choice.** Data is a set of rectangles updated frequently. Why is a dynamic R-tree a more reasonable candidate than a pure quadtree?

### Selected Suggested Answers

- **Exercise 1:** Distribution skew concerns where data is located and its density; workload skew concerns where and what kinds of queries/updates concentrate.
- **Exercise 2:** A geometric midpoint does not necessarily divide point counts evenly; if data clusters on one side, most points take the same branch.
- **Exercise 3:** Median balances point counts and usually controls height; it does not automatically optimize overlap or pruning for all queries.
- **Exercise 4:** The tree can keep splitting endlessly without separating the points; buckets or a depth limit are required.
- **Exercise 5:** A single query intersects multiple MBRs and must expand multiple subtrees even if few objects actually match.
- **Exercise 6:** Queries read dead entries, leaves fill up, and metadata can stay overly wide.
- **Exercise 7:** Wide MBRs cause false positives while still enclosing objects; small MBRs can cause branches holding valid objects to be pruned wrongly.
- **Exercise 8:** Node visits, candidate count, MBR overlap, tombstone ratio, or per-group query p95/p99.
- **Exercise 9:** To replay inserts/deletes/updates occurring after the snapshot, preventing lost or resurrected data.
- **Exercise 10:** When degradation is concentrated in one area or branch while the rest of the tree still performs well.
- **Exercise 11:** Benefits: base keeps bulk-load quality, new updates are cheap; costs: queries must merge sources and versioning/tombstones must be managed.
- **Exercise 12:** R-trees directly organize rectangle MBRs and support insert/delete/split; quadtrees subdivide fixed cells and can create many levels in dense areas.

## 21. Key Takeaways

Skewed data, shifting workloads, and update history can steadily slow down a spatial index even while it continues returning correct results. KD-trees can lose point-count balance or prune poorly; quadtrees can subdivide too deeply on dense clusters and cannot separate duplicate points; R-trees can accumulate wide MBRs and high overlap. Monitor node visits, candidate counts, selectivity, overlap, tombstone ratios, and latency by query group. Maintenance tools include median rebuilds, partial rebuilds, leaf merges, tombstone compaction, reinsertion, and static base plus delta index architectures. During online rebuilds, synchronize all updates occurring after the snapshot and keep MBRs covering all active objects. Schedule maintenance from real metrics, preserve correctness before optimizing speed, and benchmark with skewed data and representative workloads.
