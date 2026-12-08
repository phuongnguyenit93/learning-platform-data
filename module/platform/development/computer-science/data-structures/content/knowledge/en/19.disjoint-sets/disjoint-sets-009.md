# Maintaining Size and Aggregate Information for Each Group

Disjoint Set Union (DSU), also called Union-Find, maintains a partition of elements into disjoint groups. The two foundational operations are finding the representative of the group containing an element and merging two groups. In many problems, merely knowing whether two elements belong to the same group is not enough: we also need to know **how many elements are in a group, their sum of values, minimum/maximum value, or another statistic**.

DSU can maintain such information at very low cost if we pick the right metadata and update it at the right time. The single most important rule is: **metadata for a group is stored at the group's representative root**. When two distinct groups are merged, we combine the metadata of both roots; when two elements are already in the same group, there is nothing to combine. Path compression during find only changes parent-tree shape without altering group membership, so aggregates never need to be recomputed.

This lesson belongs to the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the emphasis is on **invariants, operations, and time/space complexity**. This lesson focuses on maintaining size and aggregates per component in DSU, combining metadata on union, handling the same-group case, and verifying consistency after operation sequences.

## 1. How Does DSU Represent Disjoint Groups?

Suppose there are n elements numbered 0 to n-1. Initially each element is its own group. DSU represents each group by a rooted tree:

- Each element has a parent pointer `parent`.
- A root is an element with `parent[root] = root`.
- Every element in the same group follows parent pointers and eventually reaches the same root.
- Two elements belong to the same group if and only if their finds return the same root.

Example:

~~~text
Group A:                 Group B:

      0                       4
     / \                     /
    1   2                   5
       /
      3

Elements of A share root 0.
Elements of B share root 4.
~~~

A DSU tree is not a search tree. There is no key ordering among elements, and tree shape serves solely to find representatives quickly.

### 1.1. Two Foundational Operations

- **find(x):** returns the representative root of the group containing x.
- **union(a, b):** if a and b belong to different groups, merges the two groups; if already in the same group, leaves the partition unchanged.

With union by size and path compression, a sequence of m operations on n elements has nearly linear amortized cost, usually written O(m α(n)), where α is the extraordinarily slowly growing inverse Ackermann function.

## 2. Component Size Is the Most Basic Metadata

To know how many elements belong to the group containing x, we store a `size` array. The meaning of `size[root]` is **the number of elements in the component represented by root**.

Initially:

~~~text
parent = [0, 1, 2, 3, 4]
size   = [1, 1, 1, 1, 1]
~~~

Each element is the root of a single-element group, so each root's size equals 1.

After union(0, 1):

~~~text
parent = [0, 0, 2, 3, 4]
size   = [2, 1, 1, 1, 1]
~~~

Root 0 represents group {0, 1}, so size[0] = 2. The value size[1] is no longer valid metadata for a root; node 1 is no longer a representative.

After union(2, 3), then union(0, 2):

~~~text
parent = [0, 0, 0, 2, 4]
size   = [4, 1, 1, 1, 1]
~~~

The group rooted at 0 has four elements {0, 1, 2, 3}. Size values at positions 1, 2, and 3 may hold leftover values from earlier, so **only read size[find(x)]**.

### 2.1. Size Invariant

For every root r:

\[
size[r] = |\{x \mid find(x)=r\}|.
\]

In other words, size at a root must equal the number of elements actually belonging to that component.

For a non-root node, `size[node]` must not be used to answer component size queries. It may be an outdated value; an implementation may delete it or leave it for debugging, but algorithms must access metadata only through the root.

## 3. How Does Union by Size Maintain Sizes?

When merging two groups, first find the roots of both elements. Call the two roots ra and rb.

- If ra == rb, the two elements are already in the same group: do not change parent, size, or aggregates.
- If they differ, choose the root of the larger group as the new root.
- Attach the root of the smaller group as a child of the larger root.
- Add the two group sizes at the new root.

Pseudocode:

~~~text
union(a, b):
    ra = find(a)
    rb = find(b)

    if ra == rb:
        return false

    if size[ra] < size[rb]:
        swap ra and rb

    parent[rb] = ra
    size[ra] = size[ra] + size[rb]

    return true
~~~

If the two groups have equal size, either root can be chosen as the new root under a consistent rule. The resulting partition is identical regardless of which specific root is picked.

### 3.1. Why Attach the Smaller Tree Under the Larger Tree?

Union by size limits DSU tree height before path compression. Each time an element's depth increases, it must belong to a smaller tree attached to a larger tree or one of at least equal size. Therefore the size of the component containing that element at least doubles.

An element cannot increase in depth more than O(log n) times because a component cannot exceed n elements. Thus pre-compression height is O(log n).

Path compression makes subsequent find paths even shorter. Combining both techniques yields O(α(n)) amortized cost per operation.

## 4. Maintaining Multiple Aggregates Simultaneously

Besides size, each component can carry multiple aggregate statistics. For example, each element i has a weight `value[i]`. We can maintain:

- sum[root]: sum of weights of all elements in the group.
- min_value[root]: minimum weight.
- max_value[root]: maximum weight.
- size[root]: number of elements.

Initially each component has one element:

~~~text
value = [7, 2, 9, 4]

size      = [1, 1, 1, 1]
sum       = [7, 2, 9, 4]
min_value = [7, 2, 9, 4]
max_value = [7, 2, 9, 4]
~~~

If group {0,1} merges with group {2,3}, the new root's metadata is computed by combining the metadata of the two roots:

- size = 2 + 2 = 4.
- sum = 9 + 13 = 22.
- min = min(2, 4) = 2.
- max = max(7, 9) = 9.

Result:

~~~text
Component: {0, 1, 2, 3}

size      = 4
sum       = 22
min_value = 2
max_value = 9
~~~

These combination operations are all O(1), so maintaining a fixed number of aggregates does not change the asymptotic complexity order of union.

## 5. Rules for Combining Metadata at the Root

Each type of aggregate has its own combination function.

| Metadata | Initial value for element x | Combining two groups A, B |
| --- | --- | --- |
| size | 1 | sizeA + sizeB |
| sum | value[x] | sumA + sumB |
| minimum | value[x] | min(minA, minB) |
| maximum | value[x] | max(maxA, maxB) |
| xor | value[x] | xorA XOR xorB |
| gcd | value[x] | gcd(gcdA, gcdB) |
| count by type | 1 if x belongs to target type, else 0 | countA + countB |

Addition, min, max, xor, and gcd are associative; many aggregates are also commutative. Because DSU can choose the winning root based on size, aggregates should normally not depend on which root wins.

### 5.1. Using Sum and Count to Compute Averages

Do not store only `average` and take the average of two averages on merge. For instance, group A has 2 elements with average 10; group B has 8 elements with average 20. The average of the whole group is not (10+20)/2 = 15.

Store the pair (sum, count):

\[
average = \frac{sum}{count}.
\]

On merge:

\[
sum_{new}=sum_A+sum_B,\qquad
count_{new}=count_A+count_B.
\]

Then compute the average on query. This illustrates choosing metadata rich enough to combine accurately.

### 5.2. Variance Statistics

To compute variance, you can store count, sum, and sum of squares:

\[
variance = \frac{sumSq}{count} -
\left(\frac{sum}{count}\right)^2.
\]

On merge, add each corresponding component. In floating-point systems, consider rounding error and use more numerically stable statistical algorithms if high precision is required.

### 5.3. Metadata Is Not Always Additive

For example, the number of distinct elements in a component cannot always be computed as distinctA + distinctB, because the two groups might contain the same label. To count unique labels, you must store a set structure and merge sets, typically using small-to-large merging; the cost is then no longer O(1) per union.

Principle: only use an O(1) combine formula when the metadata genuinely suffices to derive the result of the union of two groups.

## 6. Updating Aggregates on Successful Union

After finding both roots and selecting the winning root, metadata must be combined **before discarding any needed information from the losing root**. For commutative aggregates, the order of addition/combination does not affect the result.

General pseudocode:

~~~text
union(a, b):
    ra = find(a)
    rb = find(b)

    if ra == rb:
        return false

    if size[ra] < size[rb]:
        swap ra and rb

    parent[rb] = ra

    size[ra] = size[ra] + size[rb]
    aggregate[ra] = combine(aggregate[ra], aggregate[rb])

    component_count -= 1
    return true
~~~

You can set parent after combining metadata, as long as both roots and old metadata are read properly. What matters is performing the update consistently and never treating the metadata of a node that became a non-root as if it were still a representative.

### 6.1. Case Where Two Elements Are Already in the Same Group

For example, calling union(1, 3) when find(1) == find(3):

- Do not add size again.
- Do not add sum again.
- Do not update min/max.
- Do not decrement component_count.
- Return false or a "no change" status.

This case is crucial in graphs: an edge may connect two vertices already connected via another path. If you blindly add aggregates even when the roots match, size and sum will inflate falsely despite an unchanged member set.

### 6.2. The Losing Root Retains Old Metadata

After attaching rb under ra, metadata at rb is no longer used for component queries. You may leave old values or delete/reset them to prevent confusion. Never rely on rb's metadata after union; all queries must call find to obtain the current root.

## 7. Path Compression Does Not Re-Combine Aggregates

Path compression in find changes paths toward the root:

~~~text
Before find(3):

       0
       |
       1
       |
       2
       |
       3

After find(3):

       0
     / | \
    1  2  3
~~~

The elements in the component remain identical. No elements are added or removed; only parent pointers are shortened.

Therefore:

- size[root] does not change.
- sum[root] does not change.
- min/max[root] does not change.
- component_count does not change.

Do not update aggregates during path compression steps. Doing so is both unnecessary and risks double-counting metadata if intermediate subtrees are mistakenly treated as separate groups.

## 8. Python DSU Maintaining size, sum, min, and max

The example below uses union by size and path halving. Metadata is meaningful only at roots; query APIs always call find first.

~~~python
class DSU:
    def __init__(self, values):
        self.n = len(values)
        self.parent = list(range(self.n))
        self.size = [1] * self.n
        self.total = list(values)
        self.minimum = list(values)
        self.maximum = list(values)
        self.component_count = self.n

    def find(self, x):
        if not 0 <= x < self.n:
            raise IndexError("element out of DSU range")

        # Path halving: shorten path while finding root.
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]

        return x

    def union(self, a, b):
        ra = self.find(a)
        rb = self.find(b)

        if ra == rb:
            return False

        # The larger component's root is kept.
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra

        # Attach smaller root to larger root.
        self.parent[rb] = ra

        # Combine metadata at the new root.
        self.size[ra] += self.size[rb]
        self.total[ra] += self.total[rb]
        self.minimum[ra] = min(self.minimum[ra], self.minimum[rb])
        self.maximum[ra] = max(self.maximum[ra], self.maximum[rb])

        self.component_count -= 1
        return True

    def component_size(self, x):
        return self.size[self.find(x)]

    def component_sum(self, x):
        return self.total[self.find(x)]

    def component_min(self, x):
        return self.minimum[self.find(x)]

    def component_max(self, x):
        return self.maximum[self.find(x)]

    def same(self, a, b):
        return self.find(a) == self.find(b)
~~~

### 8.1. Usage Example

~~~python
values = [7, 2, 9, 4, 6]
dsu = DSU(values)

assert dsu.component_size(0) == 1
assert dsu.component_sum(0) == 7

assert dsu.union(0, 1) is True
assert dsu.component_size(0) == 2
assert dsu.component_sum(1) == 9
assert dsu.component_min(0) == 2
assert dsu.component_max(1) == 7

assert dsu.union(2, 3) is True
assert dsu.union(0, 2) is True

assert dsu.same(1, 3)
assert dsu.component_size(3) == 4
assert dsu.component_sum(2) == 22
assert dsu.component_min(1) == 2
assert dsu.component_max(0) == 9
assert dsu.component_count == 2

# Two elements already in the same group: do not add metadata again.
before_size = dsu.component_size(0)
before_sum = dsu.component_sum(0)
before_components = dsu.component_count

assert dsu.union(1, 3) is False
assert dsu.component_size(0) == before_size
assert dsu.component_sum(0) == before_sum
assert dsu.component_count == before_components
~~~

Component query methods accept any element in the group. They call find to retrieve the root, then read metadata at that root.

## 9. Maintaining Aggregates with a Generic combine Function

If there are multiple types of metadata, you can bundle them into an object or tuple and define a combine function. For example, a component storing (count, sum, min, max):

~~~python
def combine_aggregate(left, right):
    left_count, left_sum, left_min, left_max = left
    right_count, right_sum, right_min, right_max = right

    return (
        left_count + right_count,
        left_sum + right_sum,
        min(left_min, right_min),
        max(left_max, right_max),
    )
~~~

Each root holds an aggregate. On a successful union:

~~~python
aggregate[ra] = combine_aggregate(aggregate[ra], aggregate[rb])
~~~

If each combine is O(1), union remains O(α(n)) amortized, dominated by find. If the aggregate contains a large map or set and combine must iterate over many elements, the combine cost must be added to the analysis.

### 9.1. Combination Must Match Group Semantics

An aggregate is not merely a convenient computation; it must accurately reflect the union of members. For example:

- Sum: add both sums.
- Min/max: take min/max of both aggregate values.
- Count by type: add counter vectors if groups are disjoint.
- Set of unique labels: must union both sets, not add distinct counts.
- Average: combine sum and count, do not average two averages.
- Median: storing only each group's median is insufficient to compute the merged median.

Before adding metadata, answer: from the aggregates of A and B, can the aggregate of A ∪ B be computed without accessing individual elements?

## 10. Querying Component Information

Once metadata is maintained, queries are concise:

| Query | How to compute | Amortized cost |
| --- | --- | --- |
| Two elements in same group? | find(a) == find(b) | O(α(n)) |
| Group size | size[find(x)] | O(α(n)) |
| Group sum | total[find(x)] | O(α(n)) |
| Group min/max | minimum/maximum[find(x)] | O(α(n)) |
| Component count | component_count | O(1) |

Aggregate queries do not scan all members of a group. They simply find the root and read pre-maintained metadata.

### 10.1. Component Count

If DSU starts with n singleton elements, component_count = n. Each successful union reduces the component count by exactly one. A union that fails because both elements are already in the same group does not change the component count.

Thus:

\[
components = n - (\text{number of successful unions}).
\]

Do not decrement component_count unconditionally on every union call.

## 11. When an Element's Value Changes

A different scenario from union is updating an attribute of an element inside a group.

Suppose value[x] changes from old to new. For a sum aggregate, it can be updated via a delta:

\[
sum[root] \mathrel{+}= new-old,\quad root=find(x).
\]

Example:

~~~python
def add_to_component_total(dsu, x, delta):
    root = dsu.find(x)
    dsu.total[root] += delta
~~~

This function updates the component sum when the intent is to shift element x's contribution by delta.

However, min/max is not easy to update when the element currently holding the extremum increases/decreases or is removed. If the current minimum increases, knowing only the old minimum and x's new value is not enough to find the next minimum. You would need extra structures like a multiset/frequency map, a heap with lazy deletion, or recomputation from members when needed.

### 11.1. Standard DSU Does Not Support Splitting Groups

Standard DSU is optimized for **merging groups**. It does not support removing an element from a component or splitting a component into two groups in nearly constant time.

If an application needs to delete edges in a graph and update connected components, regular DSU is not enough. You may need offline dynamic connectivity with rollback DSU, a segment tree over time, or specialized dynamic connectivity structures.

## 12. Which Aggregates Combine in O(1)?

Several aggregates fit DSU very well:

| Aggregate | Metadata to store | Combine on merge |
| --- | --- | --- |
| Size | size | Addition |
| Total weight | sum | Addition |
| Min/max | min, max | min/max |
| XOR | xor | XOR |
| GCD | gcd | gcd |
| Counts for fixed categories | counts array/vector | Element-wise addition |
| Mean / average | sum, count | Add both |
| Mean and variance | count, sum, sumSq | Add components |
| Set of distinct elements | set/map | Set union, cost depends on size |

If a counter vector has fixed dimension k, combine takes O(k), so union costs O(α(n)+k). If k is a small constant, it can usually be treated as O(α(n)); if k grows with n, state it explicitly.

### 12.1. Ordered or Non-Commutative Metadata

Union by size can switch which root wins depending on size. For commutative aggregates like sum/min/max, that poses no issue. For non-commutative combination operations or those depending on member order, DSU provides no natural merge order.

You must define root-independent semantics, store enough information to combine in a canonical order, or choose another data structure. Never rely on the chosen root representing the "first element" or "left group".

## 13. Verifying DSU and Metadata Invariants

A validator for DSU should verify:

1. Every parent[i] lies within valid index bounds.
2. Following parent eventually reaches a root.
3. There are no cycles in parent chains.
4. Every root points to itself.
5. size[root] equals the number of elements found to have that root.
6. Aggregates at each root match the result computed from members.
7. Number of roots equals component_count.
8. If using union by size, only verify that root size metadata is accurate; non-roots are not required to hold up-to-date values.

### 13.1. Validator for DSU with Sum and Size

~~~python
def validate_dsu(dsu, values):
    n = dsu.n

    if len(values) != n:
        return False
    if len(dsu.parent) != n or len(dsu.size) != n:
        return False
    if len(dsu.total) != n:
        return False

    for p in dsu.parent:
        if not isinstance(p, int) or not 0 <= p < n:
            return False

    # Find roots using a bounded walk to detect cycles.
    roots = []
    for start in range(n):
        node = start
        steps = 0

        while dsu.parent[node] != node:
            node = dsu.parent[node]
            steps += 1
            if steps > n:
                return False

        roots.append(node)

    # Recompute size and sum from actual members.
    actual_size = [0] * n
    actual_sum = [0] * n

    for x, root in enumerate(roots):
        actual_size[root] += 1
        actual_sum[root] += values[x]

    root_count = 0
    for r in range(n):
        if dsu.parent[r] == r:
            root_count += 1
            if dsu.size[r] != actual_size[r]:
                return False
            if dsu.total[r] != actual_sum[r]:
                return False

    return root_count == dsu.component_count
~~~

This illustrative validator checks parent bounds, detects cycles, then recomputes size and sum. It assumes `values` holds each element's current contribution and `total[root]` must equal that sum. If DSU stores min/max or other metadata, add corresponding recomputations.

### 13.2. Validator Complexity

For clarity, the validator walks the parent chain for each element. This simple version has O(n²) worst-case if the structure is already corrupted with long paths; it is suited for illustrations and small tests.

It can be optimized to O(n) using three-color state or root memoization after cycle detection. Either way, a validator must avoid calling normal `find` before verifying parent chains are acyclic, since `find` could loop forever on a corrupted structure.

## 14. Testing Union Sequences Against a Reference Model

A simple reference model can store a member set for each group. On union, find the two sets containing a and b; if different, merge them. This approach is slower than DSU, yet easy to verify and suitable for small tests.

~~~python
def reference_union(groups, a, b):
    group_a = next(g for g in groups if a in g)
    group_b = next(g for g in groups if b in g)

    if group_a is group_b:
        return False

    group_a.update(group_b)
    groups.remove(group_b)
    return True


def check_dsu_against_reference(dsu, groups, values):
    assert validate_dsu(dsu, values)

    for group in groups:
        representative = next(iter(group))
        for x in group:
            assert dsu.same(representative, x)
            assert dsu.component_size(x) == len(group)
            assert dsu.component_sum(x) == sum(values[y] for y in group)

    assert dsu.component_count == len(groups)
~~~

In practical tests, keep a mapping from each element to its reference group to avoid linear scans over all sets. The goal is logical independence from DSU, not raw speed.

### 14.1. Cases to Test

- Union two singleton elements.
- Union two groups of different sizes.
- Union two groups of equal size.
- Union two elements already in the same group.
- Union an element with itself.
- Multiple repeated unions of the same pair.
- Repeated finds to trigger path compression.
- Groups with negative, zero, positive, and duplicate values.
- One group growing gradually over many merges.
- n = 0 and n = 1.
- Aggregates with extreme values or special data types.

After each operation, verify component count, size, sum/min/max, and `same` relations. Path compression should be interleaved to confirm metadata stays unchanged.

## 15. Practical Applications

### 15.1. Connected Components in Graphs

Each vertex is a DSU element. When reading an edge (u,v), call union(u,v). After processing edges:

- component_size(u) gives the size of the component containing u.
- component_count gives the number of connected components.
- sum[root] can store the total vertex weight in the component.
- min/max can store the smallest/largest ID in the component.

For instance, a social network can maintain the number of accounts in each connected group and the group's total activity score as connection relations are added.

### 15.2. Kruskal and Edge Weight Totals

In Kruskal's algorithm, DSU checks whether an edge connects two different components or forms a cycle. Component size metadata can assist statistics or heuristics, while the total edge weight of a spanning tree does not automatically equal the sum of vertex weights in the component; define aggregates according to the exact data being tracked.

### 15.3. Data Clustering

If each record is an element and similarity rules trigger union operations, DSU can maintain record counts and total scores per cluster. When two clusters connect, metadata combines immediately at the root.

DSU does not decide on its own whether two records belong in the same cluster; business logic determines the unions.

## 16. Common Mistakes

1. **Reading size[x] instead of size[find(x)].** x may no longer be a root.
2. **Adding size before checking whether the two roots differ.** Repeated unions will inflate size falsely.
3. **Updating aggregates at the losing root.** The losing root no longer represents the component after merging.
4. **Forgetting to swap roots in union by size.** Can attach the larger tree under the smaller tree and break the height bound.
5. **Averaging averages instead of summing sum/count.** Group averages must be weighted by element count.
6. **Assuming path compression requires re-adding aggregates.** Group membership does not change during path compression.
7. **Using an insufficient aggregate.** Two medians are not enough to compute the median of the union of two groups.
8. **Adding distinct counts even when two groups share labels.** Set union must account for overlap.
9. **Decrementing component_count on every union.** Only successful unions decrease the component count.
10. **Using standard DSU for edge deletion/component splitting.** Merge-only DSU does not support splitting groups.
11. **Reading non-root metadata as current values.** Only roots hold meaningful metadata.
12. **Thinking size is the number of nodes in a parent subtree.** size is the number of elements in the component, not direct children or tree height.
13. **Ignoring member attribute updates.** If a value changes, aggregates like sum must be adjusted explicitly.
14. **Calling find on a corrupted parent array with a cycle.** Validators must detect cycles first to avoid infinite loops.
15. **Assuming every combine operation is O(1).** Map/set aggregates or large vectors can take time proportional to data size.

## 17. Time and Space Complexity

With n elements, union by size combined with path compression:

| Operation | Cost |
| --- | --- |
| Initialize n singletons | O(n) |
| find | O(α(n)) amortized |
| union | O(α(n)) amortized if combine is O(1) |
| component_size / sum / min / max | O(α(n)) amortized due to find |
| component_count | O(1) |
| Basic DSU space | O(n) |
| Each fixed O(1) aggregate per root | Still O(n) total space |

If combining metadata takes C time, union costs O(α(n)+C) amortized. If metadata is a set containing up to n total elements merged via small-to-large, analyze that cost separately.

Path compression and union by size provide a nearly constant amortized guarantee; do not write O(1) worst-case for an individual find. A single parent path can be O(log n) long under union by size before compression.

## 18. Practice Exercises and Hints

**Exercise 1.** Initially there are 6 singleton elements. After 4 successful unions, how many components are there?

*Hint:* Each successful union decrements component_count by exactly 1; the result is 6-4 = 2.

**Exercise 2.** Two components have sizes 3 and 5. If the size-3 root wins due to buggy code, what must the new size metadata be and what becomes suboptimal?

*Hint:* The new size must still be 8, but attaching the larger tree under the smaller tree forfeits the union-by-size guarantee and can increase height.

**Exercise 3.** Why must union(a,b) call find before updating size?

*Hint:* size is meaningful only at roots. a and b may be non-roots; the true representatives of both components must be located.

**Exercise 4.** Two groups have (sum,count) equal to (20,2) and (180,9). What is the average of the merged group?

*Hint:* Sum 200, count 11, average = 200/11; do not take the simple average of 10 and 20 because the two groups have different sizes.

**Exercise 5.** If find compresses a path, does sum[root] need to be updated? Why?

*Hint:* No. Path compression only modifies parent pointers, not set membership.

**Exercise 6.** Two elements already share a root, yet union still adds sum. What bug can occur?

*Hint:* The component sum gets double-counted despite no new elements; size and component_count can also become wrong if updated unconditionally.

**Exercise 7.** Can min/max of two components be combined in O(1)? What must be stored?

*Hint:* Yes, store min and max at the root; merge using min(minA,minB) and max(maxA,maxB).

**Exercise 8.** Why is storing only distinct_count for each component insufficient to compute distinct_count on merge?

*Hint:* Two groups may contain overlapping labels; you need to know the intersection or store a set structure to union accurately.

**Exercise 9.** An application needs to delete edges and may split a component in two. Is standard DSU appropriate?

*Hint:* No. Standard DSU only supports merging; an appropriate dynamic connectivity or offline rollback algorithm is required.

**Exercise 10.** If a DSU stores subtree_size at every node, must non-root nodes hold the latest metadata?

*Hint:* No if the API only queries components through the root. Metadata is meaningful at roots; non-roots may retain old values.

## 19. Key Takeaways

- DSU represents each group by a parent tree; **the root is the component representative**.
- For every root r, **size[r]** must equal the number of elements with find(x)=r; read metadata only after finding the root.
- Union by size attaches the smaller group's root under the larger group's root, then adds sizes at the winning root.
- Aggregates like sum, min, max, xor, gcd, or counters can be maintained if a valid combine function exists with suitable cost.
- When two elements already share a root, union changes neither size, aggregates, nor component_count.
- Path compression only changes parent paths, not membership; never re-combine aggregates.
- Average should be derived from sum/count; median or distinct count generally requires richer metadata.
- Standard DSU supports merging, not splitting components when edges are deleted.
- Every component query should call find first; non-root metadata may be stale.
- With O(1) combine, find/union and aggregate queries take O(α(n)) amortized time; space for a fixed number of metadata fields is O(n).

When designing DSU with group information, think of each root as a summary of the entire component. Whenever two distinct roots merge, combine the two summaries once; if roots are already identical or only path compression runs, metadata does not change. This design keeps size and aggregate queries fast while preserving disjoint-set invariants.
