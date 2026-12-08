# Storing Update History with Persistent Data Structures

## 1. The problem: querying data at multiple points in time

Suppose we manage a sequence A and receive consecutive operations:

- Set `A[i]` to `x`.
- Add `delta` to `A[i]`.
- Query sum `A[l]+…+A[r−1]`.
- Query sum **in the state before an update**.
- Create a **new branch** from an old version and continue updating independently.

An ordinary array or segment tree stores only the current state: changing one value overwrites sum nodes along its path. If after 10,000 edits we discover we need the state at edit 17, recovering it from current memory may be impossible.

A **persistent data structure** preserves old versions after updates. Each update produces a new version; old versions remain untouched. We can query history without replaying all events from scratch.

This lesson focuses on a **persistent segment tree via path copying** because it directly illustrates structural sharing: storing range sums, creating new nodes along the point-update path, and sharing everything else. In addition, it explains the version model, differences from rollback and event sourcing, offline query applications, and a standalone Java 17 program with a reference oracle.

## 2. What does "persistent" mean in data structures?

In algorithms, **persistence** does not necessarily mean writing data to disk. It means continuing to access **past states** even after updates occur.

Three key concepts:

- **Ephemeral:** keeps only one current state; updates mutate nodes in place. A mutable segment tree is an example.
- **Partial persistence:** past versions can be queried, yet updates apply only to the latest version.
- **Full persistence:** past versions can be queried **and new versions can branch from any old version**. History can branch rather than form a single line.

The Java code here supports **full persistence**: call updates with any existing version ID. Both the old version and prior branches stay intact.

**Confluent persistence** also permits merging two independent versions into a new version under custom rules; path copying alone does not provide this automatically. For instance, merging two edits modifying `A[3]` requires a conflict-resolution policy, not simply OR-ing two root pointers.

### 2.1. Persistence is not disk durability, rollback, or retroactivity

- **Rollback/undo:** reverting to an earlier state. A system can roll back via a change stack and discard newer states; that is not full persistence if it cannot retain access to all branches.
- **Full-array snapshot:** calling `clone()` on every edit to save all `n` values. This preserves history, yet costs O(n) time and memory **per update**.
- **Event sourcing:** recording an event log and recomputing state via replay, optionally with checkpoints. It solves history at the system layer, not via pointer sharing in persistent trees.
- **MVCC (multi-version concurrency control):** databases keep multiple record versions to support snapshot isolation and transactions. The versioning idea is similar, yet also involves transactions, visibility, garbage collection, and concurrency.
- **Retroactive algorithms:** permit inserting or deleting **events at a past timestamp** and updating states at **subsequent** timestamps. Branching from an old snapshot does not automatically update existing future branches, so persistence **is not retroactivity**.

## 3. Version model must be explicit

Let version 0 be the initial sequence. Each update creates a new version ID without overwriting any existing version. Given:

**`A₀ = [2, −1, 3, 4, 0]`**, we have:

| Version | Derived from | Operation | Sequence values | Sum |
|---:|---:|---|---|---:|
| v0 | Initial | None | `[2,−1,3,4,0]` | 8 |
| v1 | v0 | Set `A[1]=5` | `[2,5,3,4,0]` | 14 |
| v2 | v1 | Add `−2` to `A[3]` | `[2,5,3,2,0]` | 12 |
| v3 | v0 | Set `A[4]=7` | `[2,−1,3,4,7]` | 15 |
| v4 | v1 | Fork without edit | `[2,5,3,4,0]` | 14 |

Branching diagram:

```text
v0: [ 2,-1, 3,4,0] --set(1,5)--> v1: [2,5,3,4,0]
 |                                      |             |
 |--set(4,7)--> v3: [2,-1,3,4,7]       |--add(3,-2)->v2: [2,5,3,2,0]
                                        |
                                        |--fork------->v4: [2,5,3,4,0]
```

**`v3` and `v2` are not "sequential states" of each other.** They branch from different paths. A version ID is a **snapshot identifier**, not necessarily a timestamp along a single linear history.

Several queries can be answered immediately:

- `sum(v0,[0,5))=8`.
- `sum(v1,[0,5))=14`.
- `sum(v2,[1,4))=5+3+2=10`.
- `sum(v3,[3,5))=4+7=11`.
- `diff(v3,v0,[0,5))=15−8=7`.
- `fork(v1)` shares the exact same root node while creating a new version ID; no new tree nodes are allocated.

### 3.1. Indexing and query conventions

This lesson uses 0-based indexing and **half-open ranges `[l,r)`**: covering indices `l,l+1,...,r−1`. Valid queries satisfy `0≤l≤r≤n`. When `l=r`, the empty range sum is 0 without error.

Point updates require `0≤i<n`. Valid version IDs range from 0 to `versionCount−1`. Querying a nonexistent version or invalid index throws `IllegalArgumentException` **before** altering history.

**Difference of two versions** must state direction clearly. In Java, `difference(newer, older, l, r)` means `sum(newer,l,r)−sum(older,l,r)`. The name `"newer"` only indicates subtraction direction desired by the caller, **without requiring** the first version to descend from the second. Comparing two distinct branches is still valid arithmetic, though never interpret it as "the number of edits between two versions."

## 4. Plain segment tree: root holds range sum

A segment tree built over A of length `n≥1`. The root manages `[0,n)`, with sum equal to the total of all `n` elements. A node managing `[lo,hi)` with more than one element splits at:

**`mid = lo + floor((hi−lo)/2).`**

Its two children manage `[lo,mid)` and `[mid,hi)`. Each node stores:

**`sum(node) = sum(left) + sum(right)`**,

while leaf `[i,i+1)` stores `A[i]`. Because each leaf represents one position and the binary tree partitions into two nonempty subranges, the tree has **`n` leaves and `n−1` internal nodes**, totaling **`2n−1` nodes**.

A mutable segment tree sets `A[i]=x` by modifying the leaf and recomputing nodes along the path to the root. If you save a pointer to the old root yet mutate those shared nodes underneath it, the old root sees the **new** values. That is a common pitfall: **saving root pointers is insufficient** if nodes mutate in place.

## 5. Path copying: copying only the path from root to leaf

In a persistent tree, every `Node` is **immutable**. When updating index `i`:

1. Start from the root of the specified version.
2. Descend into the child branch containing `i`.
3. **Create a new Node** for the leaf holding the new value.
4. While returning up, create a new parent Node with one pointer to the **updated** branch and one pointer to the **unchanged old** branch.
5. Append the new root to the version table; **never mutate** the original version's root or Nodes.

Illustrating an update on a left-side leaf:

```text
Old version:              New version:

       oldRoot                 newRoot
        /   \                  /    \
      oldL  oldR            newL     \____ oldR (SHARED)
      / \                   /   \
    oldA oldB            newA    \___ oldB (SHARED)
      |
   old leaf               new leaf

Branches not containing the modified index are shared.
```

In practice a subtree can contain thousands of leaves; path copying never duplicates those leaves. It simply keeps a **reference to the immutable subtree**.

### 5.1. Pseudocode for point-set

```text
set(node, lo, hi, index, newValue):
    if hi-lo == 1:
        return new Leaf(newValue)

    mid = lo + (hi-lo)/2
    if index < mid:
        newLeft  = set(node.left, lo, mid, index, newValue)
        newRight = node.right           // shared
    else:
        newLeft  = node.left            // shared
        newRight = set(node.right, mid, hi, index, newValue)

    return new Node(newLeft, newRight,
                    newLeft.sum + newRight.sum)
```

Call `newRoot=set(oldRoot,0,n,i,x)` and append `newRoot` to `roots`. Each recursive call returns a fresh node; old nodes stay untouched.

### 5.2. Proof that history stays intact

Induction on the height of the updated range:

- **Leaf:** returns a brand-new leaf holding `x`, leaving the old leaf unchanged.
- **Internal node:** by inductive hypothesis, the updated child is a new valid tree, while the other child points straight to the immutable old subtree. The new parent stores the sum of both children, so it is accurate, and no fields on the old parent Node are mutated.

Hence the new root represents the sequence after one point change; the old root still represents the prior sequence. This argument works regardless of negatives or duplicates, provided sums use a wide enough numeric type.

### 5.3. How many nodes does one update create?

The root-to-leaf path has length O(log n), as each step halves the segment length roughly by two. Each level creates one Node, so:

- **Time per point update: O(log n)**.
- **New Nodes per point update: O(log n)**.
- Everything else **is shared**, without multiplying node counts by version count.

For `n=5`, the initial tree has `2n−1=9` Nodes. Updating index 1 has path length 3 Nodes; index 3 has 4; index 4 has 4. After the three updates in the example, total Nodes created is `9+3+4+4=`**20**, even though five versions exist (`v4` only forks).

Copying the entire tree every time for three updates would allocate `3×9` extra Nodes; cloning the array each time costs O(n) memory per update. Path copying saves enormously when `n` is large and each update edits few elements.

## 6. Querying range sums on a version

Querying `sum(version,l,r)` fetches the root of that exact version ID and runs a standard segment tree query:

```text
query(node, segL, segR, qL, qR):
    if [segL,segR) is disjoint from [qL,qR):
        return 0
    if [segL,segR) lies completely inside [qL,qR):
        return node.sum
    mid = segL + (segR-segL)/2
    return query(left, segL, mid, qL, qR)
         + query(right,mid, segR, qL, qR)
```

Returning 0 on disjoint segments uses the **identity element** of addition. For `min` queries, the identity must be `+∞`; for `max`, `−∞`. Never copy a sum query directly to a min/max tree while still returning 0 for disjoint segments.

Queries only **read** nodes reachable from the chosen root, never changing pointers or sums, and **allocate zero new Nodes**. Correctness follows because nodes cover disjoint subsegments whose union equals `[l,r)`.

### 6.1. Why is range sum O(log n), not O(n)?

For a contiguous query `[l,r)`, at each depth at most one partition segment straddles the left boundary and one straddles the right boundary; fully contained segments return `node.sum` immediately without descending. Total visited nodes is O(log n), unlike scanning every element. Query call-stack memory is also O(log n).

### 6.2. Comparing two versions

To find the net change between two snapshots:

**`delta(vB,vA,l,r) = sum(vB,l,r)−sum(vA,l,r).`**

Each sum query takes O(log n), so `delta` remains O(log n). This simplifies comparing two states in audits, before–after charts, or algorithm experiments.

**Do not confuse sum difference with edit count:** if one index increases by 5 and then decreases by 5, `delta` is 0 despite two update events. If event history itself is needed, keep a separate log or metadata; a persistent segment tree stores only **values** at each version.

## 7. Point addition and free branching

A point-add `add(base,index,delta)` can be implemented as:

1. Read old value at `index` in `base`: O(log n).
2. Compute `newValue=oldValue+delta`.
3. Create a new version via `set(base,index,newValue)`: O(log n).

Total time O(log n), creating **one** new version. The Java code does this to avoid duplicating update logic while preserving immutability.

**Branching:** Even after `v0→v1→v2`, calling `set(v0,4,7)` creates `v3` branching from **`v0`**, leaving `v1` and `v2` untouched. That is full persistence. Calling `fork(v1)` appends the old root reference as `v4` with **0** Node allocations, and the new version can later diverge independently via path copying.

### 7.1. Event order and noncommutativity

`set(i,x)` and `add(i,d)` do not commute at the same `i`:

- `set(i,5)` then `add(i,2)` gives 7.
- `add(i,2)` then `set(i,5)` gives 5.

If two branches edit the same index, there is no single "natural merge" valid for all application semantics. If edits touch disjoint indices with independent point-sets, you can define custom merge rules; **do not** infer automatic merging merely from immutable Nodes.

## 8. Time and memory analysis

Assume `n≥1` initial elements, `u` true **point updates**, `q` sum queries, `b` forks (fork only appends a version ID), and tree height `H=O(log n)`.

| Operation | Time | New Nodes |
|---|---|---:|
| Build from `n` elements | O(n) | `2n−1` |
| `set` from any version | O(log n) | O(log n) |
| `add` at one position | O(log n) | O(log n) |
| `sum(version,l,r)` | O(log n) | 0 |
| `get(version,i)` | O(log n) | 0 |
| `difference(vB,vA,l,r)` | O(log n) | 0 |
| `fork(version)` | Amortized O(1) to append root to `ArrayList` | 0 |
| Dropping a referenced version ID | Depends on root retention / GC policy | Cannot automatically free subtrees immediately |

Total time for build + `u` updates + `q` queries + `b` forks is **`O(n+(u+q)log n+b)`**; memory for Nodes and root references is roughly **`O(n+u log n+b)`**. When `b=0` and every update creates one version, this is commonly written **`O(n+u log n)`**.

### 8.1. Memory is more than just `long` values

Each Java `Node` carries an object header, two child references, a `long sum` field, and alignment padding; one million Nodes can consume **tens of MB** depending on the JVM. The O(n+u log n) bound describes growth rate, not exact byte count. At huge scale, store trees in parallel primitive arrays (`leftChild[]`, `rightChild[]`, `sum[]`) using integer Node indices, object pools, or arena layouts.

### 8.2. Trees do not require power-of-two padding

When `n=5`, splitting `[0,5)` at `mid=2` yields halves of 2 and 3 elements. Leaf count stays `n` and total Nodes stay `2n−1`. Padding `n` up to a power of two with dummy leaves is unnecessary unless an implementation chooses to.

### 8.3. Branch memory remains total Nodes allocated

If `v1` and `v2` point to an unchanged subtree, **only one** copy of that subtree's Nodes exists on the heap. Even if 1,000 versions point to it, it is never replicated 1,000 times. However, keeping every version's root forever prevents Java GC from reclaiming Nodes reachable from any retained root.

## 9. Applications in queries and offline processing

### 9.1. Time-travel queries

A system receives updates at times `t=1,2,3,...` and saves the root after each step. To ask "sum over `[l,r)` after event `t`," fetch `root[t]` and query. Each historical query takes O(log n) without replaying `t` events.

Queries can arrive **after** all updates finish and in arbitrary order (e.g., querying `t=50` then `t=7`). This makes persistent segment trees powerful for **offline queries**: prepare roots once, then answer arbitrary snapshot queries.

### 9.2. Comparing what-if scenarios

Save `v0` as a baseline configuration. Create branch `A` from `v0` with one change and branch `B` from `v0` with another. Querying sums on the same range across both branches compares scenarios cleanly, without undoing `A`'s changes before testing `B`.

This is a major advantage over mutable segment trees + undo stacks, because maintaining multiple live branches simultaneously with undo/redo logs is far clumsier.

### 9.3. Range k-th queries with persistent frequency trees

An advanced application: given array `a[1..n]`. Coordinate-compress values into `0..M−1`. Build `root[t]` as a **frequency tree** of prefix `a[1..t]` by updating `+1` at `a[t]`'s rank.

To find the k-th smallest element in index range `[l,r]` (1-based), grab **two prefix roots**: `root[r]` and `root[l−1]`. Frequencies in the range equal the difference between the two prefixes, so while descending:

- `leftCount = sum(root[r].left) − sum(root[l−1].left)`.
- If `k≤leftCount`, descend left.
- Otherwise descend right with `k'=k−leftCount`.

This costs O(log M) per k-th query after O(n log M) preprocessing—commonly called a **"Chairman Tree"** in competitive programming.

**Crucial condition:** these `root[t]` trees are **cumulative prefixes** of nonnegative frequency increments. Never blindly apply count subtraction and k-th descent to two arbitrary branches containing negative point-sets. Subtracting two general versions still yields a signed number, yet need not represent a valid histogram.

### 9.4. Offline alternatives when full persistence isn't needed

When all queries are known up front, sometimes you can simply **sort by time** and process sequentially with a mutable segment tree, or use **Mo's algorithm with modifications**, or time-ordered Fenwick trees. Those methods can save memory while restricting query patterns or answering order.

Persistent segment trees excel when historical queries arrive in random order, branching what-if scenarios exist, or multiple snapshots must stay accessible simultaneously. They are not the only option for every problem mentioning "history."

## 10. Comparing history-management approaches

| Approach | Point update | Historical query | Memory for `u` updates | Branching support |
|---|---|---|---|---|
| Clone full array each time | O(n) | O(r−l) if summed directly | O(un) | Yes, memory-heavy |
| Clone full segment tree each time | O(n) | O(log n) | O(un) | Yes |
| Mutable segment tree + undo log | O(log n) + change log | Must roll back / replay in order | Depends on log | Hard to keep parallel branches |
| Path-copy persistent segment tree | O(log n) | O(log n) | O(n+u log n) | Yes, full when updating old roots |
| Append-only prefix sum | Amortized O(1) | O(1) prefix/range sum on accumulated prefixes | O(n) | Does not support arbitrary point set |
| Event sourcing + checkpoints | Domain-dependent | Replay from checkpoint | Depends on checkpoint frequency | Needs custom branch design |

Never claim "Fenwick trees cannot be persistent": versioned Fenwick trees and alternative structures exist for similar goals. The table compares **typical usage** of these techniques.

## 11. Correctness conditions of the Java 17 implementation

The demo uses `long[]` values, `long` range sums, and immutable `Node`s:

- `Node` has `final` fields for left child, right child, and `sum`. No setters; nodes never mutate after creation.
- `PersistentHistory` holds a mutable `roots` list to assign version IDs. A version's root is never reassigned once added.
- `n` ranges from 1 to 100,000; initial and updated values are bounded within **`−10⁹` to `+10⁹`**, keeping every range sum magnitude `≤10¹⁴`, safe in signed `long`.
- `set` and `add` accept any valid **`baseVersion`**, not just the latest.
- `add` checks overflow via `Math.addExact`, then validates value bounds before creating a version.
- `get`, `sum`, and `difference` allocate zero Nodes.
- `fork` appends one root reference to `roots`, allocating zero Nodes.
- Operations rejected due to invalid version/index/range never create half-finished versions.

### 11.1. Arithmetic safety

If a `long[]` input holds values near `Long.MAX_VALUE`, range sums can overflow even if every individual leaf fits. The Java code enforces `n≤100_000` and `|value|≤10⁹`, bounding all range sums by `10¹⁴`. Addition uses `Math.addExact` to catch errors if future edits violate bounds.

For problems needing numbers beyond `long`, consider `BigInteger` or modular arithmetic as required. **Sums modulo P are not equivalent to true signed sums**, so never swap numeric types carelessly when order/difference comparisons matter.

### 11.2. Immutable tree Nodes alone do not make the class thread-safe

Nodes can be shared safely across versions as long as **nobody mutates them**. However, `ArrayList<Node> roots` and the `createdNodes` counter remain mutable; the sample class **does not** promise thread safety under concurrent writers and readers. In production, publish roots safely, synchronize version ID allocation, and manage version lifecycles and GC policies.

### 11.3. Version reclamation and garbage collection

If an application no longer needs certain versions, it can drop references to their roots. Only Nodes no longer reachable from **any** retained root can be collected by Java GC; a shared subtree stays alive as long as any version points to it.

The Java code only appends versions and **does not support deletion** to keep the example clear. Never promise O(1) total memory while keeping unbounded history forever.

## 12. General correctness proof

### 12.1. Tree invariant

For every Node in version `v` covering `[lo,hi)`:

**`node.sum = sum of A_v[lo..hi−1]`**.

Base case: leaves hold `A_v[i]`. Inductive step: internal Nodes sum both partitioning subtrees, so they hold the exact sum.

### 12.2. Persistence invariant

Once version `v`'s root enters `roots`, no update mutates any Node reachable from it. Every update allocates new Nodes along the path and links to immutable old subtrees. Hence every `sum`/`get` on version `v` returns identical results before and after updates creating other versions.

### 12.3. Complexity proof

Halving segment trees have height O(log n). Updates walk one `root→leaf` path, allocating one Node per level: O(log n) time and new Nodes. Range sum traverses boundary-straddling and fully covered segments in O(log n); root lookup is O(1) via `ArrayList`. Across `u` updates, total Nodes are O(n+u log n).

### 12.4. Self-verification principles

To ensure a persistent tree never silently mutates older versions, **never verify only the latest version against itself**. Use an independent oracle storing a list of **small array clones** in tests. On updating `baseVersion`, clone `base`'s array, edit one element, and append to the oracle. After every step, randomly pick old versions and ranges to verify:

**`sumTree(version,l,r) == sumArrayMirror(version,l,r).`**

Also verify version differences, point gets, root sharing on fork, version counts, new Node counts, and invalid index/range errors.

## 13. Complete Java 17: branching persistent segment tree

`PersistentSegmentTreeHistoryDemo.java` below is a **self-contained** Java 17 program with no external dependencies. It uses `Node` with `final` fields to guarantee updates never alter old subtrees. `roots` maps each version ID to its tree root.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Random;

public final class PersistentSegmentTreeHistoryDemo {
    private PersistentSegmentTreeHistoryDemo() {}

    static final class Node {
        final Node left;
        final Node right;
        final long sum;

        Node(Node left, Node right, long sum) {
            this.left = left;
            this.right = right;
            this.sum = sum;
        }
    }

    static final class PersistentHistory {
        static final long VALUE_LIMIT = 1_000_000_000L;
        private final int n;
        private final ArrayList<Node> roots = new ArrayList<>();
        private long createdNodes = 0;

        PersistentHistory(long[] initial) {
            if (initial == null || initial.length < 1
                    || initial.length > 100_000) {
                throw new IllegalArgumentException(
                    "array length must be 1..100000"
                );
            }
            n = initial.length;
            for (long value : initial) checkValue(value);
            roots.add(build(initial, 0, n));
        }

        private static void checkValue(long value) {
            if (value < -VALUE_LIMIT || value > VALUE_LIMIT) {
                throw new IllegalArgumentException(
                    "value outside [-1e9,1e9]"
                );
            }
        }

        private Node leaf(long value) {
            createdNodes++;
            return new Node(null, null, value);
        }

        private Node join(Node left, Node right) {
            createdNodes++;
            return new Node(
                left, right, Math.addExact(left.sum, right.sum));
        }

        private Node build(long[] a, int lo, int hi) {
            if (hi - lo == 1) return leaf(a[lo]);
            int mid = lo + (hi - lo) / 2;
            Node left = build(a, lo, mid);
            Node right = build(a, mid, hi);
            return join(left, right);
        }

        private Node rootAt(int version) {
            if (version < 0 || version >= roots.size()) {
                throw new IllegalArgumentException("unknown version");
            }
            return roots.get(version);
        }

        private void checkIndex(int index) {
            if (index < 0 || index >= n) {
                throw new IllegalArgumentException("invalid index");
            }
        }

        private void checkRange(int left, int right) {
            if (left < 0 || right < left || right > n) {
                throw new IllegalArgumentException("invalid [l,r)");
            }
        }

        private Node pathCopySet(
                Node old, int lo, int hi, int index, long value) {
            if (hi - lo == 1) return leaf(value);
            int mid = lo + (hi - lo) / 2;

            if (index < mid) {
                Node newLeft = pathCopySet(
                    old.left, lo, mid, index, value);
                return join(newLeft, old.right);
            } else {
                Node newRight = pathCopySet(
                    old.right, mid, hi, index, value);
                return join(old.left, newRight);
            }
        }

        int set(int baseVersion, int index, long value) {
            Node base = rootAt(baseVersion);
            checkIndex(index);
            checkValue(value);
            Node next = pathCopySet(base, 0, n, index, value);
            roots.add(next);
            return roots.size() - 1;
        }

        int add(int baseVersion, int index, long delta) {
            rootAt(baseVersion);
            checkIndex(index);
            long previous = get(baseVersion, index);
            long next = Math.addExact(previous, delta);
            checkValue(next);
            return set(baseVersion, index, next);
        }

        int fork(int baseVersion) {
            roots.add(rootAt(baseVersion));
            return roots.size() - 1;
        }

        private long query(Node node, int lo, int hi, int ql, int qr) {
            if (qr <= lo || hi <= ql) return 0;
            if (ql <= lo && hi <= qr) return node.sum;
            int mid = lo + (hi - lo) / 2;
            return Math.addExact(
                query(node.left, lo, mid, ql, qr),
                query(node.right, mid, hi, ql, qr));
        }

        long sum(int version, int left, int right) {
            Node root = rootAt(version);
            checkRange(left, right);
            if (left == right) return 0;
            return query(root, 0, n, left, right);
        }

        long get(int version, int index) {
            checkIndex(index);
            return sum(version, index, index + 1);
        }

        long difference(
                int newVersion, int oldVersion, int left, int right) {
            return Math.subtractExact(
                sum(newVersion, left, right),
                sum(oldVersion, left, right));
        }

        boolean sharesRoot(int a, int b) {
            return rootAt(a) == rootAt(b);
        }

        int versionCount() { return roots.size(); }
        long nodeCount() { return createdNodes; }
    }

    private static void check(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
    }

    private static long slowSum(long[] a, int left, int right) {
        long result = 0;
        for (int i = left; i < right; i++) {
            result += a[i];
        }
        return result;
    }

    public static void main(String[] args) {
        long[] original = {2, -1, 3, 4, 0};
        PersistentHistory history = new PersistentHistory(original);
        original[0] = 999; // Cannot alter immutable version 0.

        int v1 = history.set(0, 1, 5);
        int v2 = history.add(v1, 3, -2);
        int v3 = history.set(0, 4, 7);
        int v4 = history.fork(v1);

        System.out.println("v0 total=" + history.sum(0, 0, 5));
        System.out.println("v1 total=" + history.sum(v1, 0, 5));
        System.out.println(
            "v2 range[1,4)=" + history.sum(v2, 1, 4));
        System.out.println(
            "v3 range[3,5)=" + history.sum(v3, 3, 5));
        System.out.println(
            "v4 fork(v1) total=" + history.sum(v4, 0, 5));
        System.out.println(
            "delta(v3,v0)=" + history.difference(v3, 0, 0, 5));
        System.out.println(
            "v0 unchanged=" +
                (history.get(0, 0) == 2
                    && history.get(0, 1) == -1));
        System.out.println(
            "fork root shared=" + history.sharesRoot(v1, v4));
        System.out.println(
            "nodes=" + history.nodeCount()
                + ", versions=" + history.versionCount());
        System.out.println(
            "empty range sum=" + history.sum(v2, 2, 2));

        check(v1 == 1 && v2 == 2 && v3 == 3 && v4 == 4,
            "version ids must be sequential");
        check(history.nodeCount() == 20,
            "sample path-copy node count");
        boolean invalidRejected = false;
        try {
            history.sum(100, 0, 1);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        System.out.println(
            "invalid version rejected=" + invalidRejected);
        check(invalidRejected, "invalid version not rejected");

        // Independent oracle: actual full-array copies for SMALL tests.
        // Production structure never stores these mirror arrays.
        Random rng = new Random(5082026L);
        for (int trial = 0; trial < 1_400; trial++) {
            int n = 1 + rng.nextInt(25);
            long[] seed = new long[n];
            for (int i = 0; i < n; i++) {
                seed[i] = rng.nextInt(201) - 100;
            }

            PersistentHistory h = new PersistentHistory(seed);
            ArrayList<long[]> mirrors = new ArrayList<>();
            mirrors.add(seed.clone());
            int updates = 0;

            for (int step = 0; step < 28; step++) {
                int base = rng.nextInt(mirrors.size());
                int mode = rng.nextInt(3);
                long[] next = mirrors.get(base).clone();
                int newVersion;

                if (mode == 0) {
                    int i = rng.nextInt(n);
                    long value = rng.nextInt(2001) - 1000;
                    next[i] = value;
                    newVersion = h.set(base, i, value);
                    updates++;
                } else if (mode == 1) {
                    int i = rng.nextInt(n);
                    long delta = rng.nextInt(51) - 25;
                    next[i] += delta;
                    newVersion = h.add(base, i, delta);
                    updates++;
                } else {
                    newVersion = h.fork(base);
                    check(h.sharesRoot(base, newVersion),
                        "fork should share the root");
                }

                check(newVersion == mirrors.size(),
                    "version ID mismatch");
                mirrors.add(next);

                // Check arbitrary historic snapshots, not just latest.
                for (int j = 0; j < 4; j++) {
                    int version = rng.nextInt(mirrors.size());
                    int other = rng.nextInt(mirrors.size());
                    int left = rng.nextInt(n + 1);
                    int right = left + rng.nextInt(n - left + 1);
                    int index = rng.nextInt(n);

                    long expected = slowSum(
                        mirrors.get(version), left, right);
                    long otherExpected = slowSum(
                        mirrors.get(other), left, right);

                    check(h.sum(version, left, right) == expected,
                        "historic range sum trial=" + trial);
                    check(h.get(version, index)
                            == mirrors.get(version)[index],
                        "historic point get trial=" + trial);
                    check(h.difference(
                            version, other, left, right)
                            == expected - otherExpected,
                        "historic difference trial=" + trial);
                }
                check(h.versionCount() == mirrors.size(),
                    "version count changed unexpectedly");
            }

            int maxPath = 1;
            int span = n;
            while (span > 1) {
                span = (span + 1) / 2;
                maxPath++;
            }
            check(h.nodeCount()
                    <= (2L * n - 1) + (long) updates * maxPath,
                "too many nodes allocated by path copying");
            check(h.nodeCount() >= 2L * n - 1,
                "initial binary tree node count");
        }

        System.out.println("Random branching histories: 1400 PASS");
    }
}
```

### 13.1. Compile and run

```bash
javac -encoding UTF-8 PersistentSegmentTreeHistoryDemo.java
java PersistentSegmentTreeHistoryDemo
```

**Deterministic output:**

```text
v0 total=8
v1 total=14
v2 range[1,4)=10
v3 range[3,5)=11
v4 fork(v1) total=14
delta(v3,v0)=7
v0 unchanged=true
fork root shared=true
nodes=20, versions=5
empty range sum=0
invalid version rejected=true
Random branching histories: 1400 PASS
```

### 13.2. Reading the code in order

**`Node`:** each node stores `left`, `right`, `sum`, all `final`. Leaves have `left/right=null`, yet `query` descends only when segment length `>1`. Nodes omit parent pointers because recursion tracks segment intervals top-down from the root.

**`build`:** constructs exactly `2n−1` Nodes. Initially reads `long[]` to build, after which `main` mutates the source array. Version 0's root still holds initial values because leaves store `long` values directly, not references to the input array.

**`pathCopySet`:** follows the single child branch containing `index`, allocating one new Node per level. The sibling reference passes unmodified from the old tree into `join`. Thus versions share maximal unchanged subtrees.

**`set(baseVersion,index,value)`:** validates version/index/value, builds the new tree, and appends the root. Even setting the same existing value allocates a path-copied version; that keeps the implementation simple, though a no-op optimization could reuse the root when the value didn't change.

**`add(baseVersion,index,delta)`:** reads the old value from **`baseVersion`**, not the latest version, then adds and calls `set`. If adding exceeds value limits, no new version is created.

**`fork(baseVersion)`:** allocates zero Nodes, appending a reference to the existing root. Both versions share root identity right after `fork`; once either updates later, the new version path-copies while the other stays intact.

**`sum(version,l,r)`:** reads the half-open `[l,r)` sum in the chosen version's root. `[l,l)` returns 0. **`difference(new,old,l,r)`:** subtracts two sum queries; argument order determines result sign.

**`nodeCount`:** tracks cumulative Nodes allocated since instance creation, not live Nodes post-GC or Nodes exclusive to the current version. With `n=5`, build allocates 9 Nodes; three updates create `3+4+4=11` Nodes; `fork` creates 0, printing 20.

### 13.3. Randomized branching test suite

The program generates **1,400 random histories**, each with `n=1..25` elements, executing 28 operations of point-set, point-add, or fork on **a randomly chosen `baseVersion` from anywhere in history**.

After each operation, the test maintains a list of `long[]` arrays **independent** of the tree (test-only). It performs **4 random checks per step** across arbitrary versions, verifying:

1. Range sum `[l,r)` on an arbitrary version against direct summation of the oracle array.
2. Point value at an arbitrary index against the oracle array.
3. Sum difference between two arbitrary versions against oracle sums.
4. Sequential version IDs, incrementing version count by 1 per operation.
5. `fork` preserves root identity; branching updates on old versions never affect other versions.
6. Allocated Node count never exceeds `(2n−1)+updates·(ceil(log₂n)+1)`, matching O(log n) per update.

This totals **39,200 operations** across 1,400 histories and **156,800 query-comparison rounds** (each round checking `sum`, `get`, and `difference`). Keeping old versions in the oracle after every update catches mutation bugs that latest-version-only tests miss.

### 13.4. Extended checks worth adding

When deploying into a real system, add tests for:

- Single element `n=1` with multiple updates from the same root.
- Values near `±10⁹`, heavy add/subtract sequences, and full-range queries.
- Querying old versions after creating thousands of child branches.
- Empty ranges `[l,l)`, left boundary 0, and right boundary `n`.
- Negative/oversized version IDs, out-of-bounds indices, `l>r`, out-of-bounds values, and overflowing deltas.
- Input snapshot isolation: mutating the source array after construction must not affect version 0.
- Memory/GC scaling and concurrency under multiple readers/writers.

The demo avoids brute-force array cloning at `n=100,000` because cloning whole arrays per version would consume excessive resources; full-array cloning is solely for small test instances.

## 14. Common implementation mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Saving only root pointers while mutating Nodes in place | All old versions change too | Immutable Nodes, path-copy updated path |
| Copying the entire tree on every update | O(n) Nodes per update | Allocate only O(log n) new Nodes |
| Defaulting all versions to build off the latest | Loses branching | `set`/`add` must take `baseVersion` |
| Reading index value from latest version when adding onto old version | Wrong value on branch | Read from `baseVersion`'s root |
| Forgetting to append new root to version list | New version lost | Append root once after successful update |
| Overwriting an old slot in `roots` `ArrayList` | Rewrites history | `roots` is append-only |
| Treating `fork` as cloning the tree | Unnecessary O(n) allocation | `fork` shares the root |
| Assuming root-sharing `fork` can never diverge | Confuses pointer aliasing with mutation | Subsequent updates path-copy |
| Using `[l,r]` when API specifies `[l,r)` | Off-by-one | Standardize on half-open |
| Forgetting to return 0 for empty sum range | Errors or garbage | `sum(v,l,l)=0` |
| Using identity 0 for min/max | Wrong answers with negative/positive values | Use `+∞`/`−∞` appropriately |
| Using `int` to store sums of many elements | Overflow | Use `long` or `BigInteger` |
| Unbounded `long` totals | Can overflow even with valid leaves | Bound `n` and leaves, use `Math.addExact` |
| Querying another version and subtracting backwards | Reversed delta sign | `difference(new,old)=new−old` |
| Calling sum difference the number of edits | Wrong when edits cancel | Maintain a separate event log |
| Claiming O(log n) while cloning arrays on every update | Code contradicts theory | Measure new Node count and inspect code |
| Querying invalid version ID | Confusing `IndexOutOfBounds` | Validate version ID |
| Assuming persistence means database disk writes | Terminological confusion | Distinguish immutable versions from durability |
| Assuming `fork` alters older timelines | Confusing with retroactivity | `fork` creates an independent branch |
| Assuming two branches auto-merge | Update conflicts | Define explicit merge policy |
| Subtracting two arbitrary roots and assuming nonnegative histogram | Breaks k-th queries | Subtract only valid prefix frequency trees |
| Adding lazy propagation while mutating old children | Breaks persistence | Copy touched Nodes/children too |
| Keeping all roots forever ignoring GC | Application memory leak | Define retention/compaction policy |
| Allowing unsynchronized writers to mutate `ArrayList` | Races / corrupted version IDs | Synchronize root publication and updates |
| Using coordinate compression then adding keys shifting order | Old versions misindexed | Lock key mapping or use dynamic trees |

## 15. Variants and advanced techniques

### 15.1. Range updates with persistent lazy propagation

In a segment tree with lazy propagation, a range-add can store a "lazy" tag at a covering node. To stay persistent, whenever pushing lazy down or updating a child, **never mutate** a node belonging to an older version. Instead clone affected nodes, attach new lazy tags, and update sums consistently.

Common bug: `pathCopy` on point updates yet `pushDown` mutates two child nodes shared with an older version, corrupting historical queries. A persistent range-update tree needs its own invariant proof and random differential testing. **Do not** assume the point-update code here already supports O(log n) range-add.

### 15.2. Dynamic persistent segment tree

When the index range is huge—say `[0,10⁹)`—yet few positions are updated, allocate nodes lazily on demand instead of prebuilding `2n−1` nodes. Null nodes implicitly represent sum 0; each point update allocates O(log U) new Nodes where `U` is domain width. This helps when coordinates cannot be pre-compressed.

In offline coordinate compression, key mappings must be fixed up front from all known data. Inserting a new key later between already-compressed coordinates shifts indices and invalidates old versions; that changes the model rather than being a simple point update.

### 15.3. Persistent map/trie/treap

Immutable balanced search trees, immutable tries, or HAMTs produce new map/set versions on insert/delete with structural sharing. When keys are not array indices or queries are primarily key-based lookups/updates, these structures can outperform segment trees.

Persistent treaps support split/merge by key or position, yet must clone mutated nodes and keep balance; treap "merge" in the split/merge sense does not resolve history conflicts between **two diverging versions**.

### 15.4. Persistent DSU and rollback DSU

DSU with a change-stack rollback is great for offline dynamic connectivity and time divide-and-conquer. True persistent DSU is harder because mutable DSU path compression edits many parent pointers. If historical DSU snapshots are needed, pick an explicit persistent design rather than naively copying mutable DSU code.

### 15.5. History retention policies in real systems

Full persistence makes creating thousands of experimental branches easy, yet unused versions still hold references to subtrees. A production system must decide:

- Which versions need long-term retention?
- Are timestamps, transaction IDs, and audit logs needed alongside root IDs?
- Should subtrees be archived/serialized as a DAG to avoid duplicating on disk?
- Who can create/read branches, and when is a snapshot consistent?
- Are root counts, memory budgets, or periodic compaction needed?

Persistent data structures solve **in-memory snapshot retention**; crash-safe persistence (*durability*) remains a separate storage problem.

## 16. Exercises with answers

**Ex 1.** What does persistent data structure mean? *Answer:* updates produce a new state while keeping old states queryable.

**Ex 2.** How does partial persistence differ from full persistence? *Answer:* partial only updates the latest version; full allows updates from any past version.

**Ex 3.** Is storing root pointers enough if Nodes mutate in place? *Answer:* no, old versions would see mutated data.

**Ex 4.** Where does path copying allocate new Nodes? *Answer:* along the single `root→leaf` path containing the updated index.

**Ex 5.** How are subtrees unrelated to an update handled? *Answer:* shared via immutable references.

**Ex 6.** For `n` leaves in a full binary tree (every internal Node has 2 children), total Nodes? *Answer:* `2n−1`.

**Ex 7.** For `n=5`, how many Nodes does the initial tree have? *Answer:* 9.

**Ex 8.** From `[2,−1,3,4,0]`, setting index 1 to 5 produces? *Answer:* `[2,5,3,4,0]`.

**Ex 9.** Sum of `v1` after that operation? *Answer:* 14.

**Ex 10.** From `v1`, adding `−2` at index 3, sum `[1,4)`? *Answer:* 10.

**Ex 11.** From `v0`, setting index 4 to 7, sum `[3,5)`? *Answer:* 11.

**Ex 12.** Full-array sum difference `v3−v0`? *Answer:* 7.

**Ex 13.** Does `fork(v1)` clone the whole tree? *Answer:* no, it only appends a root reference.

**Ex 14.** Why aren't `v2` and `v3` necessarily consecutive timestamps? *Answer:* they can branch from different ancestors.

**Ex 15.** Point update time complexity for persistent segment tree? *Answer:* O(log n).

**Ex 16.** Memory after `u` point updates? *Answer:* `O(n+u log n)`, excluding separate fork roots.

**Ex 17.** Does querying sum on an old version allocate new Nodes? *Answer:* no, it only reads Nodes.

**Ex 18.** What does an empty-range query `[l,l)` return? *Answer:* 0 for range sum.

**Ex 19.** Is 0 the identity for min queries? *Answer:* no, usually `+∞`.

**Ex 20.** Must setting an index to its existing value allocate new Nodes? *Answer:* not theoretically; the demo path-copies for simplicity.

**Ex 21.** An edit of `+5` then `−5` gives what total delta? *Answer:* 0, despite two edit events.

**Ex 22.** Is persistence synonymous with retroactive algorithms? *Answer:* no; updating an old branch does not alter existing future snapshots.

**Ex 23.** In a prefix-frequency tree, what does `root[r]−root[l−1]` represent? *Answer:* element frequencies on 1-based range `[l,r]`.

**Ex 24.** Why can't you subtract two arbitrary signed branches to find k-th? *Answer:* frequency differences could be negative, failing to form a valid histogram.

**Ex 25.** To make range-add persistent in O(log n), what needs care? *Answer:* lazy tags and `pushDown` must path-copy, never mutating children of old versions.

**Ex 26.** Why aren't `final` Java `Node` fields enough to make the whole class thread-safe? *Answer:* the `roots` list and node counter remain mutable and need synchronization.

**Ex 27.** If a version's root is deleted, are all its Nodes immediately GC'd? *Answer:* no, Nodes still reachable from other versions stay alive.

**Ex 28.** What is a good independent oracle for small `n`? *Answer:* keep a separate cloned `long[]` per version and compare `sum`/`get`/`difference`.

**Ex 29.** Cloning the array on every update takes how much memory per update? *Answer:* O(n), versus path copying's O(log n).

**Ex 30.** Why can historical queries execute in arbitrary order? *Answer:* each version has its own root, avoiding replaying earlier updates.

## 17. Pre-use checklist

1. Do we need historical queries or only current state?
2. Do we need updates from old versions (full persistence) or only the latest?
3. Are version IDs and parent versions clear, distinguishing branches from time?
4. Are Node payload and merge operation associative?
5. Are Nodes truly immutable after construction?
6. Do updates allocate new Nodes only along the modified path?
7. Are all unchanged branches safely shared?
8. Are `[l,r)` bounds, versions, and indices validated?
9. Are `sum(new)−sum(old)` semantics and argument order clear?
10. Are numeric bounds enforced to prevent sum/delta overflow?
11. Did you verify O(n) build and O(log n) point-update/query?
12. Did you budget memory for all retained roots and real Node object overhead?
13. Does `fork` create an O(1) root alias without mutating history?
14. If lazy updates are added, does `pushDown` avoid mutating old children?
15. For k-th queries via prefix root differences, is data strictly nonnegative frequencies?
16. Is there a retention / garbage collection / compaction policy?
17. Are time-travel snapshots separated from crash durability and retroactivity?
18. Have you tested with cloned-array oracles on small inputs, random `baseVersion`s, branching, and old-version queries?
19. Have you benchmarked large version counts and inspected Node counts?
20. If multiple threads update `roots`, is version publication synchronized?

## Conclusion

**Persistent data structures** preserve and query history without copying all data on every update. With a **persistent segment tree**, you simply **path-copy O(log n) Nodes** along the edited path and share immutable subtrees; point updates and range queries stay **O(log n)**, and memory after `u` updates is **`O(n+u log n)`**.

Each version holds its own root; updating from an older root spawns a **branch** without affecting sibling branches. This powers offline time-travel queries, scenario comparison, audit histories, and advanced techniques like persistent frequency trees for range k-th queries. Yet persistence is not automatically rollback, retroactivity, or crash durability: each of those requires its own model and design.
