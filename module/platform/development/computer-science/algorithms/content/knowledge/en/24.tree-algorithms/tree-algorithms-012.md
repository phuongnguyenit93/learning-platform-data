# Merging Subtree Information and Keeping the Heavy Child's Data

In **tree algorithm** problems, many queries do not ask about a path but about **all vertices inside the subtree** of a vertex. Examples include: “How many distinct colors are in the subtree of u?”, “Which color appears most often in the subtree of u?”, or “What is the sum of color labels with the highest frequency?”. Re-traversing the entire subtree for **each** u can cost **O(n²)** on a path tree.

The **DSU on tree** technique, also known as **sack** or **keeping the heavy child's data**, solves many **statistics-over-all-subtrees** queries simultaneously without rebuilding the counting structure from scratch at every vertex. The core idea is:

> For each vertex u, process all **small subtrees** first and discard their temporary data; process the **largest subtree** last and **keep its data**; then add all small branches into the kept data, add u itself, and record the answer. When returning to a parent where u is a small branch, clear the data for u's entire subtree.

This lesson explains the technique from first principles, implementation structure, and the **O(n log n)** proof, accompanied by runnable **Java 17+** code including **color coordinate compression, DFS preorder, heavy-child identification, an explicit stack simulating recursion**, a frequency structure supporting **distinct color count / maximum frequency / sum of tied mode colors**, tests with negative and zero colors, rerooting, and cross-checks against direct counting.

**Exact scope:** An undirected tree is rooted, with each vertex carrying an **integer color label**. We answer **once for all subtrees** under the chosen root, with no online color updates. DSU-on-tree is not the default solution for path queries `u–v` or repeated rerooting; those problems use different techniques.

## 1. Sample Problem: Color Frequency Statistics on Every Subtree

Given an n-vertex tree numbered `0..n−1`, rooted at r. Each vertex v has `color[v]`, which may be negative, zero, or positive. For `subtree(u)`, define:

```text
freq_u(c) =
    number of vertices v in subtree(u) with color[v] = c

distinct[u] =
    number of colors c with freq_u(c) > 0

maxFrequency[u] =
    max_c freq_u(c)

modeSum[u] =
    sum of c over all DISTINCT colors c
    satisfying freq_u(c) = maxFrequency[u]
```

Each color is added to `modeSum` **once**, not multiplied by its occurrence count. If color 2 and color 5 both appear three times (the maximum), `modeSum=2+5=7`, not `3×2+3×5`.

For every non-empty subtree, `maxFrequency>=1`. By convention, an empty tree `n=0` returns empty arrays; there is no non-empty subtree on which to compute a mode.

### Nine-Vertex Tree Example

```text
                 0 (color 2)
               /   \
        1 (1)         2 (2)
        /   \         /    \
     3 (1) 4 (3)   5 (2)  6 (3)
                    /   \
                  7 (3) 8 (2)
```

Edge list:

```text
(0,1), (0,2), (1,3), (1,4),
(2,5), (2,6), (5,7), (5,8)
```

Color array by vertex order `0..8`:

```text
color = [2,1,2,1,3,2,3,3,2]
```

Exact result table:

| u | Colors in subtree (with multiplicity) | distinct[u] | maxFrequency[u] | modeSum[u] |
| ---: | --- | ---: | ---: | ---: |
| 0 | 2,1,2,1,3,2,3,3,2 | 3 | 4 | 2 |
| 1 | 1,1,3 | 2 | 2 | 1 |
| 2 | 2,2,3,3,2 | 2 | 3 | 2 |
| 3 | 1 | 1 | 1 | 1 |
| 4 | 3 | 1 | 1 | 3 |
| 5 | 2,3,2 | 2 | 2 | 2 |
| 6 | 3 | 1 | 1 | 3 |
| 7 | 3 | 1 | 1 | 3 |
| 8 | 2 | 1 | 1 | 2 |

Highlights:

- Subtree 0 has **three colors**. Color 2 appears **four times**, beating color 3 (three times) and color 1 (twice); `modeSum[0]=2`.
- Subtree 1 has `[1,1,3]`, so color 1 leads with frequency 2.
- Subtree 5 has `[2,3,2]`, so `modeSum[5]=2`.
- If two colors tie for highest frequency, **add both labels**, rather than arbitrarily picking the smaller color.

### Why Can Traversing Each Subtree Separately Be Slow?

The simplest method: for each u, initialize an empty frequency map, traverse every vertex in u's subtree, and compute `distinct`, `maxFrequency`, and `modeSum`. Total cost is:

```text
SUM_{u in V} size[u]
```

On a path tree rooted at one endpoint:

```text
size = [n, n−1, n−2, ..., 1]
sum  = n + (n−1) + ... + 1
     = n(n+1)/2
     = Θ(n²)
```

For large n and deeply nested subtrees, **re-counting the same colors** across many ancestor levels is the bottleneck we want to eliminate.

## 2. Rooted Structure, Subtrees, and Heavy Child

Choose a root r. For each vertex u, define:

- `parent[u]`: parent of u, with `parent=-1` for the root.
- `children[u]`: direct children of u in the rooted tree.
- `size[u]`: total number of vertices in u's subtree **including u**.
- `heavy[u]`: a child with the **largest** subtree by `size`; if u is a leaf, `heavy[u]=-1`.
- Remaining children are called **light children**.

Size formula:

```text
size[u] = 1 + SUM(size[v])
                over children v of u
```

Choosing the heavy child:

```text
heavy[u] =
    argmax(size[v]) over all children v of u
```

If multiple children tie for largest size, pick **one** arbitrarily as heavy; the code picks the **smallest vertex index** for reproducibility. All remaining branches are light, even if they tie in size with the heavy child.

**Do not confuse `heavy` child with the child having the largest color value, deepest depth, or heaviest edge weight.** This technique's criterion is **the number of vertices in the subtree**.

### Nine-Vertex Example

With root 0:

```text
size = [9,3,5,1,1,3,1,1,1]

heavy[0] = 2    since size[2]=5 > size[1]=3
heavy[1] = 3    since size[3]=size[4]=1; pick smaller id
heavy[2] = 5    since size[5]=3 > size[6]=1
heavy[5] = 7    since size[7]=size[8]=1; pick smaller id
heavy[leaves] = -1
```

Heavy array:

```text
heavy = [2,3,5,-1,-1,7,-1,-1,-1]
```

A parent→child edge is called a **heavy edge** if that child is `heavy[parent]`, and a **light edge** otherwise. This classification is relative to the **root and subtree sizes**, not “heavy-weight edge” in a weighted graph.

## 3. How Does “Keeping the Heavy Branch” Core Logic Work?

At vertex u, we want statistics for all of u's subtree. It partitions as:

```text
subtree(u) =
    {u} plus subtree(v) for each child v
```

The subtrees of distinct children are **disjoint**. Therefore we can update one counting structure incrementally by adding the colors of vertices in each subtree.

DSU-on-tree establishes a keep/clear rule:

1. **Solve every light child v with `keep=false`.** Each computes answers within `subtree(v)` and then clears its temporary count data so branches do not pollute one another.
2. **Solve the heavy child h with `keep=true`.** After solving h, **keep the frequency-counting structure** containing all of `subtree(h)`.
3. **Add back the light subtrees** by iterating over their vertices and adding frequencies into the structure holding the heavy branch.
4. **Add u's own color.** Now the counting structure holds **all and only the vertices of `subtree(u)`**; record answers for u.
5. If the call for u has `keep=false`, **clear all data of `subtree(u)`** before returning; if `keep=true`, **keep it** so the parent can reuse it.

Why process the heavy branch **last**? Because if you kept the heavy data first and then called a light branch that clears the shared structure, the kept data would be wiped out. Processing light branches with `keep=false` first and then the heavy branch with `keep=true` leaves the shared structure holding **exactly the heavy branch's data** right before merging the rest.

### Crucial `keep` Rules

- `keep=false` does **not** mean “skip computing answers for this subtree.” It still computes and records answers for every vertex inside, only **clearing the working frequency structure** before returning to the parent.
- `keep=true` does **not** mean skipping light branches. Every light branch is added back before recording u's answer.
- At the root call, `keep=false` is normally passed to clean up at the end; answers already saved in output arrays remain intact.

## 4. DSU-on-Tree / Sack Pseudocode

Assume `children[u]`, `size[u]`, `heavy[u]`, DFS preorder intervals, and frequency structure `freq[color]` are ready.

```text
SOLVE(u, keep):
    h = heavy[u]

    // 1. Light branches: compute answers, then clear data.
    for each child v of u:
        if v != h:
            SOLVE(v, false)

    // 2. Heavy branch: retain all of its data.
    if h != -1:
        SOLVE(h, true)

    // 3. Merge light branches back into the heavy data.
    for each child v of u:
        if v != h:
            for each vertex x in subtree(v):
                ADD(color[x])

    // 4. Add u and save answers.
    ADD(color[u])

    distinct[u] = currentDistinct
    maxFrequency[u] = currentMaxFrequency
    modeSum[u] = currentModeSum

    // 5. Clear only if the parent does not want to keep subtree(u).
    if not keep:
        CLEAR_ALL_COLORS_IN_SUBTREE(u)
```

The order among light branches in step 1 does not affect answers, as long as all run with `keep=false` before the heavy child. This technique does **not** pick a single path or drop light vertices from answers: “keeping the heavy branch” only optimizes **counter reuse**.

### Why Can't We Merge by Adding the Three Answer Numbers of Children?

For counting **distinct colors**, you cannot write:

```text
distinct[u] =
    1 + SUM(distinct[child])
```

because **the same color can appear in multiple child subtrees**. For instance, child A has colors `{1,2}` and child B has `{2,3}`: the sum of their distinct counts is `2+2=4`, while their union is `{1,2,3}`, only 3 colors. Merging accurately requires **color/frequency state**, not just summary integers.

Likewise, you cannot simply add `maxFrequency[child]` or `modeSum[child]` at the parent: frequencies of the same color across multiple branches must be summed before finding the mode.

## 5. Data Stored in the “Sack”: Frequencies and Statistics

With color labels coordinate-compressed to IDs `0..K−1`:

```text
freq[id] = number of currently held vertices with color id

currentDistinct =
    number of ids with freq[id] > 0

currentMaxFrequency =
    max(freq[id])

currentModeSum =
    sum of ORIGINAL COLOR LABELS of all ids
    with freq[id] = currentMaxFrequency
```

**Coordinate compression** only maps colors to contiguous IDs for fast `freq[]` array access. `modeSum` still sums the **original color values**, not compressed IDs.

For instance, original colors `[-5, 1000000000, 42]` map to IDs `0,2,1` in ascending order. If colors `−5` and `42` tie for highest frequency, `modeSum` must be **37**, not `0+1=1`.

### 5.1. Adding a Vertex x

Let `c` be the compressed color ID of x:

```text
old = freq[c]
freq[c] = old + 1
now = freq[c]

if now == 1:
    currentDistinct++

if now > currentMaxFrequency:
    currentMaxFrequency = now
    currentModeSum = originalColor[c]

else if now == currentMaxFrequency:
    currentModeSum += originalColor[c]
```

Why update `modeSum` like this?

- If the new frequency **exceeds** the old max, color `c` is **uniquely** achieving the new max at that instant, so `modeSum` becomes color `c`'s original value.
- If the new frequency **equals** the current max, color `c` **just joined the top-tied group**, so add `c`'s value.
- If the new frequency is **less than** max, the mode set does not change.
- If color `c` was already at max before incrementing, it moves to `max+1` and enters the **strictly greater** branch, replacing the old mode group rather than adding itself a second time.

**Frequency tie example:**

```text
Currently:
freq[2]=2
freq[3]=1
max=2, modeSum=2

Add color 3:
freq[3]=2
max=2, modeSum=2+3=5

Add color 2:
freq[2]=3
max=3, modeSum=2
```

This is an O(1) update per vertex addition. All colors use their **original values**, including negative and zero labels.

### 5.2. Why Does Deletion Require Care?

When **decrementing a color's frequency**, `currentMaxFrequency` can drop and the mode set can change. Suppose color 2 appears three times and color 3 appears twice. Removing one vertex of color 2 makes both colors tie at frequency 2, changing `modeSum` from 2 to 5. Merely decrementing `freq` without updating the mode would be wrong.

Sack-style DSU-on-tree avoids single-color deletion complexity via one crucial rule:

> When `keep=false`, **clear the ENTIRE data of the current subtree** to reset the frequency structure to empty.

Thus we simply set `freq[color[x]]=0` for every vertex x in `subtree(u)`; once all are cleared, reset `currentDistinct=0, currentMaxFrequency=0, currentModeSum=0`. There is no need to maintain exact modes **while partially clearing**, because nobody reads answers mid-clear.

**Safety condition for fast clearing:** At the moment of clearing, the shared structure must contain **all and only the vertices of `subtree(u)`**, with no data from siblings or ancestors. This invariant is guaranteed by processing light branches first, the heavy branch last, and respecting `keep`.

If you alter the traversal flow so the structure still contains vertices outside `subtree(u)`, setting `freq` to 0 by color could wipe **occurrences of those colors outside the subtree**, corrupting every answer above.

## 6. Fast Subtree Traversal Using DFS Preorder

When adding light branches back, we need to list all vertices in `subtree(v)`. Re-running DFS from v each time still achieves O(n log n) under the light-edge bound when coded properly, yet **DFS preorder** makes access sequential and the code cleaner.

Definitions:

- `preorder[]`: vertices in DFS entry order, **parent before child**, finishing one branch completely before moving to siblings.
- `tin[u]`: position of u in `preorder`.
- `size[u]`: number of vertices in u's subtree.
- `tout[u] = tin[u] + size[u]`: **exclusive right bound**.

Subtree u corresponds to the half-open interval:

```text
preorder[tin[u] .. tout[u] - 1]
```

In the nine-vertex example, visiting neighbors in increasing index order:

```text
preorder = [0,1,3,4,2,5,7,8,6]

tin[0]=0, size[0]=9  => [0,9)
tin[1]=1, size[1]=3  => [1,4): [1,3,4]
tin[2]=4, size[2]=5  => [4,9): [2,5,7,8,6]
tin[5]=5, size[5]=3  => [5,8): [5,7,8]
```

Add an entire subtree u:

```text
ADD_SUBTREE(u):
    for i = tin[u] .. tout[u]-1:
        x = preorder[i]
        ADD(color[x])
```

Reset an entire subtree u to empty:

```text
CLEAR_SUBTREE(u):
    for i = tin[u] .. tout[u]-1:
        x = preorder[i]
        freq[compressedColor[x]] = 0

    currentDistinct = 0
    currentMaxFrequency = 0
    currentModeSum = 0
```

**Note:** This interval holds for **DFS preorder**, not depth-first-level BFS order. Nor is it an Euler tour recording both entry and exit events; here **each vertex appears exactly once**.

### 6.1. Computing `size` and `heavy` in One Reverse Pass

Traverse the tree with iterative DFS to produce `preorder` and `parent`; parents always precede children. Initialize `size[u]=1`, then iterate `preorder` backward, adding each u's size to its parent:

```text
for i = n-1 down to 1:
    u = preorder[i]
    p = parent[u]

    size[p] += size[u]

    if heavy[p] == -1 OR size[u] > size[heavy[p]]:
        heavy[p] = u
```

When inspecting child u, all of u's descendants have already been processed thanks to the reverse order, so `size[u]` is complete. To break ties by smaller ID, add the condition when sizes are equal and `u < heavy[p]`.

**Using a LIFO stack and pushing neighbors in decreasing order** pops them in increasing order, making `preorder` deterministic. Be sure to mark vertices discovered upon pushing so the same vertex cannot be pushed multiple times on non-tree inputs.

## 7. Partial Trace of Keeping the Heavy Branch

Using the nine-vertex tree rooted at 0:

```text
size[0]=9
  light child 1: size=3
  heavy child 2: size=5

size[2]=5
  heavy child 5: size=3
  light child 6: size=1

size[5]=3
  heavy child 7: size=1  (ties with 8, pick smaller id)
  light child 8: size=1
```

### 7.1. Processing Vertex 5

- Process leaf 8 as a light child: record its answer, then clear; shared structure returns to empty.
- Process leaf 7 as the heavy child and **keep** color 3 once.
- Add light `subtree(8)`: add color 2. Now colors 2 and 3 tie at frequency 1, `modeSum=2+3=5`.
- Add vertex 5 itself with color 2: color 2 rises to frequency 2, beating color 3, `modeSum=2`.
- Record results for 5: `distinct=2`, `maxFrequency=2`, `modeSum=2`.
- Since parent 2 processes 5 with `keep=true`, the data of `{5,7,8}` is **retained**.

### 7.2. Processing Vertex 2

- Light child 6 (color 3) has already been computed and cleared.
- Heavy child 5 is kept; the counter currently holds color 2 twice and color 3 once.
- Add light `subtree(6)`: color 3 rises to twice, tying colors 2 and 3, `modeSum=5`.
- Add vertex 2 itself (color 2): color 2 rises to three times, `modeSum` becomes 2.
- Record for 2: `distinct=2`, `maxFrequency=3`, `modeSum=2`.

### 7.3. Processing Root 0

- Light child 1 (colors `[1,1,3]`) is processed first, recording answers for 1,3,4 and clearing.
- Heavy child 2 (colors `[2,2,3,3,2]`) is kept: color 2 three times, color 3 twice.
- Re-add `subtree(1)` via preorder `[1,3,4]`: color 1 twice, color 3 one more time.
- Add root 0's own color 2, bringing color 2 to four occurrences.

Finally in `subtree(0)`:

```text
freq[1]=2
freq[2]=4
freq[3]=3

distinct[0]=3
maxFrequency[0]=4
modeSum[0]=2
```

Answers **do not depend** on which tied child is chosen as heavy; only the reuse work and traversal order change. Tie-breaking by ID simply ensures reproducible testing.

## 8. Why Does Complexity Drop to O(n log n)?

This is the heart of the technique. Let us prove it rather than just memorizing the bound.

### 8.1. Every Light Branch Has at Most Half the Size

At parent u, pick heavy child h with maximum subtree size. Consider any light child `v ≠ h`.

Because h is largest:

```text
size[h] >= size[v]
```

Meanwhile, u's subtree consists of u itself plus the disjoint child subtrees:

```text
size[u] >= 1 + size[h] + size[v]
        >= 1 + 2 * size[v]
```

Therefore:

```text
size[v] < size[u] / 2
```

Corollary: **Every time you step downward along a light edge on any root→vertex path, the subtree size shrinks by more than half.** After k light edges, size is at most `n/2ᵏ`; since size is at least 1, `k=O(log n)`.

**Note:** This holds even when multiple children tie for maximum size; only **one** is chosen heavy, and every other child is light and still satisfies `size[v]≤size[h]`.

### 8.2. Counting How Many Times Each Vertex Is Re-Added

Each vertex x is added once when processing itself. Afterward, x's color can be **re-added** whenever an ancestor u executes `ADD_SUBTREE(v)` for a light child v containing x.

Those ancestors causing re-additions are precisely the ancestors whose edge toward x is a **light edge**. Since every root-to-x path has at most O(log n) light edges, any vertex x is re-added at most **O(log n)** times.

Thus total `ADD_VERTEX(x)` operations across the entire algorithm are:

```text
SUM_x O(log n) = O(n log n)
```

Using `freq[]` after color compression, each addition takes O(1). Hence statistic updates take O(n log n).

### 8.3. Cost of Clearing Data

When `subtree(u)` is processed with `keep=false`, we scan its preorder interval to clear it. Vertex x is cleared in the light subtrees containing it along its ancestors (and possibly at the root). The number of such occurrences is also O(log n), so total vertices scanned during clearing is **O(n log n)**.

Because we **wipe an entire sack** and reset all statistics to 0, clearing avoids complex max-recomputation steps.

### 8.4. Preprocessing and Total Cost

- Build adjacency lists, DFS preorder, `size`, `heavy`: **O(n)** on a tree if adjacency sorting is unnecessary.
- Coordinate-compress color labels via `Arrays.sort` + `binarySearch`: **O(n log n)**.
- In the sample code, sorting adjacency lists for deterministic output: at most **O(n log n)** on a tree.
- DSU-on-tree add/clear: **O(n log n)**.
- Recording one result per vertex: **O(n)**.

Total time is **O(n log n)**, and space is **O(n+K)=O(n)** for `K≤n` distinct colors. There is no need to store a separate `HashMap` for every subtree.

### 8.5. Typical Tree Shapes

| Shape | Intuition |
| --- | --- |
| **Path tree** | Every vertex has at most one child, which is heavy; virtually no light-branch re-additions; near O(n) add work |
| **Star tree** | Leaves have `size=1`; one leaf is heavy and the rest are light; root re-adds leaves once; still O(n) add/clear in this model |
| **Balanced tree** | A path can have `Θ(log n)` light edges, so O(n log n) reflects vertices being re-added across levels |
| **Highly skewed, multi-branch tree** | Bound stays O(n log n) since every light subtree shrinks size by more than half |

**Do not claim every test performs literally `n log n` operations.** It is an **upper bound**; on path trees the algorithm is nearly linear. Actual speed also depends on color compression, cache locality, and update structure cost.

## 9. When Can DSU-on-Tree Be Used Effectively?

The technique pays off when:

1. **All queries are over subtrees** of a tree with a fixed root.
2. There is a temporary data structure supporting fast **single-vertex insertion**.
3. **Answers at a vertex** can be read directly from the active structure.
4. Temporary data of a subtree can be **cleared cleanly** after finishing a light branch, reusing memory.
5. Statistics are needed for all or many vertices, where building per-node maps would cost O(n²).

Well-suited statistics:

- Number of distinct colors/values in a subtree.
- Maximum frequency of a value in a subtree.
- Sum of labels attaining the maximum frequency.
- Number of colors appearing **exactly k times**, using an appropriate **frequency-of-frequencies** counter.
- Count of a queried color in each subtree, by reading `freq[colorId]` at answer time.
- Offline queries attached to each vertex that only need the structure currently holding that vertex's subtree.

### When Another Update Structure Is Needed

If you need **median**, k-th smallest, mex, qualifying pairs, or order statistics, pair sack with a Fenwick/segment tree, ordered set, or another structure. Then `ADD` may cost O(log n), raising total time to **O(n log² n)** or similar. Never claim O(n log n) when the per-add step is no longer O(1).

If you need online color updates interleaved with subtree queries, static DSU-on-tree **does not handle updates directly**. Consider Euler tour + BIT/segment tree for composable aggregates, Mo's algorithm with modifications, heavy-light decomposition, or specialized structures as needed.

If queries ask about **paths between two vertices u,v** instead of subtrees, sack-style DSU-on-tree does not solve them directly. Consider LCA, heavy-light decomposition, Mo on tree, or appropriate tree DP.

## 10. Distinguishing from Small-to-Large Map Merging

There is a closely related idea: **merging smaller data structures into larger ones** (*small-to-large merging*).

Suppose each subtree returns a `color→count` map:

```text
map[u] = map of child with largest map

for each other child v:
    for each (color, count) in map[v]:
        map[u][color] += count

map[u][color[u]]++
```

Always merging the **map with fewer keys** into the **map with more keys** bounds the number of times a key moves via a doubling argument, typically yielding near **O(n log n)** map operations in properly designed small-to-large solutions; if each map operation uses an O(log n) balanced tree, the bound becomes O(n log² n).

**Do not equate the two techniques:**

| Aspect | DSU-on-tree / sack keeping heavy child | Small-to-large map merging |
| --- | --- | --- |
| Retained data | **One** globally shared frequency structure | Temporary per-subtree maps, merging smaller into larger |
| “Large” decision | Usually by **subtree size** | Usually by **map key count** or structure size |
| Light-branch handling | Compute, clear; later **re-add** via Euler range | Keep child map, iterate/merge its entries |
| Re-traverse subtree? | Yes, at most O(log n) times/vertex via light edges | Not necessarily; usually iterates small map's entries |
| Best when | Clean global ADD/CLEAR and online stats in one sack | Easy to combine child states, associative merge |
| Risk | Wrong keep/clear order pollutes counts | Merging in wrong direction or copying whole maps degrades to O(n²) |

DSU-on-tree here is **not the Union-Find data structure** (*disjoint-set union*) used for connected components. The name shares the “small-into-large” intuition, yet sack uses **rooted-tree traversal and heavy children**, not `find/union` over partition sets.

### How Does It Differ from Heavy-Light Decomposition (HLD)?

HLD also marks a **heavy child** as the child with largest subtree size. However, HLD decomposes a **path `u→v`** into O(log n) heavy-chain segments for **path queries** with a segment tree, whereas sack answers **subtree vertex sets** by **retaining the heavy branch's frequency data** and re-adding light branches.

They share the lemma “every root path has O(log n) light edges,” yet their **objectives and implementations differ**.

## 11. Data Design and Input Conventions in the Java Program

The program at the end accepts:

```text
n       number of vertices
edges   list of n−1 undirected edges (u,v)
colors  array of n int color labels
root    root of the tree
```

Conventions:

- For `n≥1`, `root` lies in `[0,n−1]`; undirected edges are added **in both directions** to adjacency lists.
- A tree is a **simple undirected graph**: no self-loops, no parallel edges, connected and acyclic.
- Each vertex has **one** integer color; labels can be negative, 0, positive, or huge; coordinate-compressed before counting.
- `size[u]` includes **u itself**; `heavy[u]=-1` for leaves; if children tie for largest size, choose the **smallest-ID child**.
- `tin[u]` is the 0-based index in DFS preorder, `tout[u]=tin[u]+size[u]`, exclusive right bound.
- For `n=0`, the API requires `edges=[]`, `colors=[]`, and `root=-1`, returning empty arrays by convention.
- For `n≥1`, `root` has `parent=−1`. Having `n−1` edges alone is **not enough** to trust the input is a tree; the program also verifies acyclicity and connectivity.
- Negative colors, including `−1`, are **valid labels**, not “no color” sentinels.
- Mode sum uses `long` to add distinct `int` labels, plus `Math.addExact` to catch numeric-range bugs if the model changes later.

### Why Avoid Recursion in the Sample Code?

Standard DSU-on-tree tutorials often write two recursive DFS functions:

```text
dfsSize(u,parent)
dfsSack(u,parent,keep)
```

On very large path trees of depth O(n), Java can throw `StackOverflowError`. The complete implementation below uses:

1. A **LIFO stack** to build DFS preorder, `parent`, and `tin`.
2. **Reverse preorder traversal** to compute `size` and `heavy`.
3. A **state-machine stack of frames** to simulate the exact sequence: *light children → heavy child → add light subtrees → add u → record → optional clear*.

This eliminates dependence on JVM recursion depth while preserving the O(n log n) algorithmic argument.

## 12. Complete Java 17+ Program

Save as **`SackOnTreeDemo.java`**. The code uses `int` colors and `int`/`long` result arrays; no `HashMap` is needed for frequencies thanks to coordinate compression.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;

public class SackOnTreeDemo {
    record Report(
            int root,
            int[] parent,
            int[] subtreeSize,
            int[] heavy,
            int[] preorder,
            int[] tin,
            int[] tout,
            int[] distinct,
            int[] maxFrequency,
            long[] modeSum) {

        int[] subtreeVertices(int u) {
            if (u < 0 || u >= parent.length) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }
            return Arrays.copyOfRange(
                    preorder, tin[u], tout[u]);
        }
    }

    private static final class Frame {
        final int u;
        final boolean keep;
        int phase;
        int nextChild;

        Frame(int u, boolean keep) {
            this.u = u;
            this.keep = keep;
            this.phase = 0;
            this.nextChild = 0;
        }
    }

    private static final class Engine {
        final int n;
        final int root;
        final int[] parent;
        final int[] subtreeSize;
        final int[] heavy;
        final int[] preorder;
        final int[] tin;
        final int[] tout;
        final List<List<Integer>> children;

        final int[] compressed;
        final int[] uniqueColors;
        final int[] freq;

        final int[] distinct;
        final int[] maxFrequency;
        final long[] modeSum;

        int currentDistinct = 0;
        int currentMax = 0;
        long currentModeSum = 0;

        Engine(int n, int[][] edges,
               int[] colors, int root) {
            this.n = n;
            this.root = root;

            parent = new int[n];
            Arrays.fill(parent, -1);
            subtreeSize = new int[n];
            Arrays.fill(subtreeSize, 1);
            heavy = new int[n];
            Arrays.fill(heavy, -1);
            preorder = new int[n];
            tin = new int[n];
            tout = new int[n];

            distinct = new int[n];
            maxFrequency = new int[n];
            modeSum = new long[n];

            List<List<Integer>> adj = new ArrayList<>();
            children = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                adj.add(new ArrayList<>());
                children.add(new ArrayList<>());
            }

            for (int[] e : edges) {
                if (e == null || e.length != 2) {
                    throw new IllegalArgumentException(
                            "each edge must have two endpoints");
                }
                int u = e[0];
                int v = e[1];
                if (u < 0 || u >= n
                        || v < 0 || v >= n) {
                    throw new IllegalArgumentException(
                            "vertex index out of range");
                }
                if (u == v) {
                    throw new IllegalArgumentException(
                            "self-loop is not allowed");
                }
                adj.get(u).add(v);
                adj.get(v).add(u);
            }

            // Fix preorder for reproducible stdout.
            for (List<Integer> neighbors : adj) {
                neighbors.sort(Comparator.naturalOrder());
            }

            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> stack = new ArrayDeque<>();
            stack.push(root);
            seen[root] = true;

            int count = 0;
            while (!stack.isEmpty()) {
                int u = stack.pop();
                tin[u] = count;
                preorder[count++] = u;

                List<Integer> neighbors = adj.get(u);
                // Reverse push so popping visits smaller-id children first.
                for (int i = neighbors.size() - 1; i >= 0; i--) {
                    int v = neighbors.get(i);
                    if (v == parent[u]) {
                        continue;
                    }
                    if (seen[v]) {
                        throw new IllegalArgumentException(
                                "cycle detected");
                    }
                    seen[v] = true;
                    parent[v] = u;
                    stack.push(v);
                }
            }

            if (count != n) {
                throw new IllegalArgumentException(
                        "graph is disconnected");
            }

            // Append each child to its parent's list;
            // iterating v ascending keeps tie-breaking consistent.
            for (int v = 0; v < n; v++) {
                if (parent[v] != -1) {
                    children.get(parent[v]).add(v);
                }
            }

            // Reverse preorder: child sizes are final
            // before parent size is accumulated.
            for (int i = n - 1; i > 0; i--) {
                int u = preorder[i];
                int p = parent[u];

                subtreeSize[p] += subtreeSize[u];

                if (heavy[p] == -1
                        || subtreeSize[u] >
                                subtreeSize[heavy[p]]
                        || (subtreeSize[u] ==
                                subtreeSize[heavy[p]]
                            && u < heavy[p])) {
                    heavy[p] = u;
                }
            }
            for (int u = 0; u < n; u++) {
                tout[u] = tin[u] + subtreeSize[u];
            }

            // Compress colors in ascending value order.
            int[] sorted = colors.clone();
            Arrays.sort(sorted);
            int countUnique = 0;
            for (int i = 0; i < n; i++) {
                if (countUnique == 0
                        || sorted[i] != sorted[countUnique - 1]) {
                    sorted[countUnique++] = sorted[i];
                }
            }
            uniqueColors = Arrays.copyOf(
                    sorted, countUnique);
            compressed = new int[n];
            for (int v = 0; v < n; v++) {
                compressed[v] = Arrays.binarySearch(
                        uniqueColors, colors[v]);
            }
            freq = new int[countUnique];
        }

        private void addVertex(int v) {
            int id = compressed[v];
            int now = ++freq[id];

            if (now == 1) {
                currentDistinct++;
            }
            if (now > currentMax) {
                currentMax = now;
                currentModeSum = uniqueColors[id];
            } else if (now == currentMax) {
                currentModeSum = Math.addExact(
                        currentModeSum,
                        (long) uniqueColors[id]);
            }
        }

        private void addSubtree(int u) {
            for (int i = tin[u]; i < tout[u]; i++) {
                addVertex(preorder[i]);
            }
        }

        // Only call when sack holds EXACTLY subtree(u).
        // No need to maintain max during partial clearing,
        // because afterward the entire state becomes empty.
        private void clearSubtree(int u) {
            for (int i = tin[u]; i < tout[u]; i++) {
                int v = preorder[i];
                freq[compressed[v]] = 0;
            }
            currentDistinct = 0;
            currentMax = 0;
            currentModeSum = 0;
        }

        Report run() {
            ArrayDeque<Frame> stack = new ArrayDeque<>();
            stack.push(new Frame(root, false));

            while (!stack.isEmpty()) {
                Frame f = stack.peek();
                int u = f.u;
                List<Integer> child = children.get(u);

                if (f.phase == 0) {
                    // Phase 0: solve all light
                    // children with keep=false.
                    while (f.nextChild < child.size()
                            && child.get(f.nextChild)
                                    == heavy[u]) {
                        f.nextChild++;
                    }
                    if (f.nextChild < child.size()) {
                        int v = child.get(f.nextChild++);
                        stack.push(new Frame(v, false));
                    } else {
                        f.phase = 1;
                    }

                } else if (f.phase == 1) {
                    // Phase 1: only the heavy child has keep=true.
                    f.phase = 2;
                    if (heavy[u] != -1) {
                        stack.push(new Frame(
                                heavy[u], true));
                    }

                } else {
                    // Phase 2: sack currently holds
                    // EXACTLY subtree(heavy[u]).
                    for (int v : child) {
                        if (v != heavy[u]) {
                            addSubtree(v);
                        }
                    }
                    addVertex(u);

                    distinct[u] = currentDistinct;
                    maxFrequency[u] = currentMax;
                    modeSum[u] = currentModeSum;

                    if (!f.keep) {
                        clearSubtree(u);
                    }
                    stack.pop();
                }
            }

            return new Report(
                    root, parent, subtreeSize, heavy,
                    preorder, tin, tout,
                    distinct, maxFrequency, modeSum);
        }
    }

    static Report analyze(
            int n, int[][] edges,
            int[] colors, int root) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "n must be nonnegative");
        }
        Objects.requireNonNull(
                edges, "edges must not be null");
        Objects.requireNonNull(
                colors, "colors must not be null");

        if (colors.length != n) {
            throw new IllegalArgumentException(
                    "colors length must equal n");
        }

        if (n == 0) {
            if (root != -1) {
                throw new IllegalArgumentException(
                        "empty tree must use root -1");
            }
            if (edges.length != 0) {
                throw new IllegalArgumentException(
                        "empty tree has no edges");
            }
            return new Report(
                    -1, new int[0], new int[0],
                    new int[0], new int[0], new int[0],
                    new int[0], new int[0], new int[0],
                    new long[0]);
        }

        if (root < 0 || root >= n) {
            throw new IllegalArgumentException(
                    "root out of range");
        }
        if (edges.length != n - 1) {
            throw new IllegalArgumentException(
                    "tree must have n - 1 edges");
        }
        return new Engine(
                n, edges, colors, root).run();
    }

    static void show(
            String title, int n,
            int[][] edges, int[] colors, int root) {
        Report r = analyze(n, edges, colors, root);

        System.out.println(title
                + ": root=" + r.root()
                + ", size=" + Arrays.toString(r.subtreeSize())
                + ", heavy=" + Arrays.toString(r.heavy())
                + ", distinct=" + Arrays.toString(r.distinct())
                + ", maxFreq=" + Arrays.toString(r.maxFrequency())
                + ", modeSum=" + Arrays.toString(r.modeSum())
                + ", preorder=" + Arrays.toString(r.preorder()));
    }

    // Independent oracle, used only for small-tree testing.
    private static void checkWithBrute(
            int n, int[][] edges,
            int[] colors, int root) {
        Report result = analyze(n, edges, colors, root);

        for (int u = 0; u < n; u++) {
            Map<Integer, Integer> counts = new HashMap<>();
            ArrayDeque<Integer> stack = new ArrayDeque<>();
            stack.push(u);
            int vertices = 0;

            while (!stack.isEmpty()) {
                int x = stack.pop();
                vertices++;
                counts.merge(
                        colors[x], 1, Integer::sum);

                // Oracle intentionally scans all vertices:
                // slow but easy to read and independent of sack.
                for (int v = 0; v < n; v++) {
                    if (result.parent()[v] == x) {
                        stack.push(v);
                    }
                }
            }

            int bestCount = 0;
            long sum = 0;
            for (Map.Entry<Integer, Integer> e
                    : counts.entrySet()) {
                int count = e.getValue();
                if (count > bestCount) {
                    bestCount = count;
                    sum = e.getKey();
                } else if (count == bestCount) {
                    sum += e.getKey();
                }
            }

            if (vertices != result.subtreeSize()[u]
                    || counts.size() != result.distinct()[u]
                    || bestCount != result.maxFrequency()[u]
                    || sum != result.modeSum()[u]) {
                throw new AssertionError(
                        "mismatch at vertex " + u);
            }
        }
    }

    static void randomizedCheck() {
        Random rng = new Random(20261110L);
        int[] palette = {-2, -1, 0, 1, 2, 5};

        for (int trial = 0; trial < 300; trial++) {
            int n = 1 + rng.nextInt(18);
            int[][] edges = new int[n - 1][2];

            for (int v = 1; v < n; v++) {
                edges[v - 1][0] = v;
                edges[v - 1][1] = rng.nextInt(v);
            }

            int[] colors = new int[n];
            for (int v = 0; v < n; v++) {
                colors[v] = palette[
                        rng.nextInt(palette.length)];
            }
            int root = rng.nextInt(n);
            checkWithBrute(n, edges, colors, root);
        }
        System.out.println(
                "Random cross-check: PASS (300 trees)");
    }

    public static void main(String[] args) {
        int[][] nineEdges = {
                {0, 1}, {0, 2},
                {1, 3}, {1, 4},
                {2, 5}, {2, 6},
                {5, 7}, {5, 8}
        };
        int[] nineColors = {
                2, 1, 2, 1, 3, 2, 3, 3, 2
        };

        show("Basic nine", 9,
                nineEdges, nineColors, 0);

        Report base = analyze(
                9, nineEdges, nineColors, 0);
        System.out.println(
                "Subtree 2 in preorder: "
                        + Arrays.toString(
                                base.subtreeVertices(2)));

        show("Reroot at 2", 9,
                nineEdges, nineColors, 2);

        show("Alternating negative", 4,
                new int[][]{
                        {0, 1}, {1, 2}, {2, 3}},
                new int[]{-1, 5, -1, 5}, 0);

        show("Star tie", 5,
                new int[][]{
                        {0, 1}, {0, 2}, {0, 3}, {0, 4}},
                new int[]{10, 20, 30, 20, 30}, 0);

        show("All equal", 4,
                new int[][]{
                        {0, 1}, {0, 2}, {0, 3}},
                new int[]{7, 7, 7, 7}, 0);

        show("Single zero", 1,
                new int[0][], new int[]{0}, 0);
        show("Empty", 0,
                new int[0][], new int[0], -1);

        try {
            analyze(3,
                    new int[][]{{0, 1}},
                    new int[]{1, 2, 3}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad count: " + ex.getMessage());
        }

        try {
            analyze(4,
                    new int[][]{
                            {0, 1}, {1, 2}, {2, 0}},
                    new int[]{1, 2, 3, 4}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Cycle: " + ex.getMessage());
        }

        try {
            analyze(2,
                    new int[][]{{0, 0}},
                    new int[]{1, 2}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Self-loop: " + ex.getMessage());
        }

        try {
            analyze(2,
                    new int[][]{{0, 2}},
                    new int[]{1, 2}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad endpoint: " + ex.getMessage());
        }

        try {
            analyze(2,
                    new int[][]{{0, 1}},
                    new int[]{1}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad colors: " + ex.getMessage());
        }

        try {
            analyze(2,
                    new int[][]{{0, 1}},
                    new int[]{1, 2}, 2);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad root: " + ex.getMessage());
        }

        try {
            analyze(0, new int[0][],
                    new int[0], 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad empty root: " + ex.getMessage());
        }

        try {
            analyze(3,
                    new int[][]{{0, 1}, {0, 1}},
                    new int[]{1, 2, 3}, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Duplicate edge: " + ex.getMessage());
        }

        randomizedCheck();
    }
}
```

Run with JDK 17 or later:

```bash
javac SackOnTreeDemo.java
java SackOnTreeDemo
```

**Exact stdout:**

```text
Basic nine: root=0, size=[9, 3, 5, 1, 1, 3, 1, 1, 1], heavy=[2, 3, 5, -1, -1, 7, -1, -1, -1], distinct=[3, 2, 2, 1, 1, 2, 1, 1, 1], maxFreq=[4, 2, 3, 1, 1, 2, 1, 1, 1], modeSum=[2, 1, 2, 1, 3, 2, 3, 3, 2], preorder=[0, 1, 3, 4, 2, 5, 7, 8, 6]
Subtree 2 in preorder: [2, 5, 7, 8, 6]
Reroot at 2: root=2, size=[4, 3, 9, 1, 1, 3, 1, 1, 1], heavy=[1, 3, 0, -1, -1, 7, -1, -1, -1], distinct=[3, 2, 3, 1, 1, 2, 1, 1, 1], maxFreq=[2, 2, 4, 1, 1, 2, 1, 1, 1], modeSum=[1, 1, 2, 1, 3, 2, 3, 3, 2], preorder=[2, 0, 1, 3, 4, 5, 7, 8, 6]
Alternating negative: root=0, size=[4, 3, 2, 1], heavy=[1, 2, 3, -1], distinct=[2, 2, 2, 1], maxFreq=[2, 2, 1, 1], modeSum=[4, 5, 4, 5], preorder=[0, 1, 2, 3]
Star tie: root=0, size=[5, 1, 1, 1, 1], heavy=[1, -1, -1, -1, -1], distinct=[3, 1, 1, 1, 1], maxFreq=[2, 1, 1, 1, 1], modeSum=[50, 20, 30, 20, 30], preorder=[0, 1, 2, 3, 4]
All equal: root=0, size=[4, 1, 1, 1], heavy=[1, -1, -1, -1], distinct=[1, 1, 1, 1], maxFreq=[4, 1, 1, 1], modeSum=[7, 7, 7, 7], preorder=[0, 1, 2, 3]
Single zero: root=0, size=[1], heavy=[-1], distinct=[1], maxFreq=[1], modeSum=[0], preorder=[0]
Empty: root=-1, size=[], heavy=[], distinct=[], maxFreq=[], modeSum=[], preorder=[]
Bad count: tree must have n - 1 edges
Cycle: cycle detected
Self-loop: self-loop is not allowed
Bad endpoint: vertex index out of range
Bad colors: colors length must equal n
Bad root: root out of range
Bad empty root: empty tree must use root -1
Duplicate edge: cycle detected
Random cross-check: PASS (300 trees)
```

### Explanation of Key Tests

**Basic nine:** There are three colors 1,2,3 in the tree rooted at 0. Color 2 reaches the highest frequency 4, so `modeSum[0]=2`. The heavy child of 0 is 2; the heavy child of 2 is 5.

**Subtree 2 in preorder:** The slice `[tin[2],tout[2])=[4,9)` in `preorder` is `[2,5,7,8,6]`. It contains the exact five vertices of subtree 2 even though they are not in ascending ID order.

**Reroot at 2:** Choosing new root 2 on the same tree and color labels. Vertex 0's subtree becomes `{0,1,3,4}`; it has three colors with color 1 appearing twice, so `modeSum[0]=1`. The entire tree rooted at 2 still contains all nine vertices, giving `modeSum[2]=2`.

**Alternating negative:** On a path tree, root 0 has two labels `−1` and `5`, each appearing twice. They **tie in frequency**, so `modeSum[0]=−1+5=4`. The value `−1` is a normal color label, not a sentinel.

**Star tie:** Star tree rooted at 0 has labels `20` and `30` tying at two occurrences each; `modeSum[0]=20+30=50`. Do not pick only one of them.

**All equal:** All vertices have color 7. Root has `distinct=1`, `maxFreq=4`, `modeSum=7`. Each leaf has `maxFreq=1`.

**Single zero:** One vertex of color 0 has `distinct=1` and `maxFreq=1` yet `modeSum=0`. **A mode sum of 0 does not mean the subtree is empty**.

**Empty:** API convention allows `n=0` when `root=−1`; there are no valid vertices or subtrees to query.

**Invalid inputs:** Code rejects missing edges, cycles even with `n−1` edges, self-loops, out-of-range endpoints, mismatched `colors` length, out-of-range root, and parallel edges. It never silently alters a non-tree graph into another input.

**Random cross-check:** Uses a fixed seed to generate 300 small trees with negative/zero/positive colors and random roots. Compares every sack answer against **direct per-subtree counting**; any discrepancy throws `AssertionError` instead of printing `PASS`. This empirical verification complements the mathematical proof.

## 13. Proof of Correctness of DSU-on-Tree

### 13.1. State Invariant at Each Call

Consider the conceptual procedure `SOLVE(u,keep)`. Answers for already-solved vertices are saved in dedicated output arrays, while the working counter satisfies:

- Before starting `u` in sack order, the working data is **empty**.
- After solving a light child `v` with `keep=false`, answers inside `subtree(v)` are recorded accurately and the working data is **empty again**.
- After solving the heavy child `h` with `keep=true`, the working data holds **exactly the vertices of `subtree(h)`**.
- After adding light children and `u`, the working data holds **exactly the vertices of `subtree(u)`**, each vertex once.
- If `keep=false`, clearing resets working data to **empty**; if `keep=true`, it retains `subtree(u)` intact.

Base case: A leaf has no children. Adding its color forms a sack of one vertex; answers are recorded accurately. If `keep=false`, clearing resets to empty.

Inductive step: Assume the invariant holds for every child v of u. Light children execute on empty data and wipe cleanly when done. The heavy child keeps exactly its data. Because child subtrees are **disjoint**, adding every vertex of all light subtrees into the heavy sack causes zero duplicates. Adding u forms all of `subtree(u)`. Addition maintains exact frequencies, so `distinct`/`maxFrequency`/`modeSum` for u are all exact. Finally `keep` preserves or clears as required by the invariant.

### 13.2. Why Do Statistics Accumulate Properly When Adding Colors?

For each color c, `freq[c]` is the number of added vertices with color c. Each vertex is added **once in the current sack state**, so after assembling `subtree(u)`, `freq[c]=freq_u(c)`.

- `distinct` increments precisely when color c goes from 0 to 1.
- `maxFrequency` updates accurately when the incremented frequency exceeds the old max.
- `modeSum` resets to color c when a new max is reached, or adds c when color c ties the max; colors below max contribute nothing.

Induction over the number of additions proves the summary variables stay exact after every add. Since there are no single-element deletions while reading answers, we never need to recompute max upon decreasing frequencies.

### 13.3. Why Doesn't Direct `freq=0` Clearing Lose Data Outside the Subtree?

By the invariant, whenever `subtree(u)` must be cleared with `keep=false`, the sack holds **exactly `subtree(u)`**. Every non-zero frequency comes from vertices in that preorder interval. Setting `freq` of each color in that interval to 0 and resetting the summary variables restores the entire structure to empty.

If the same color appears multiple times, setting it to 0 multiple times does not affect the final state; intermediate frequencies during clearing do not matter since no query reads mid-clear.

### 13.4. Why Is Every Vertex Solved Exactly Once?

Each vertex occupies one position in the rooted tree. The frame state machine invokes solving **each child once**, and u records its answers in its final phase once. `ADD_SUBTREE` steps only update frequencies and **do not re-solve** already-computed vertices. Because the tree has finite n vertices, the algorithm finishes with answers for all n vertices.

### 13.5. Correctness of Color Compression

Color compression establishes a bijection from each **distinct color value** to a contiguous ID. Two vertices with the same original color get the same ID, and distinct colors get distinct IDs; hence **all frequencies and distinct counts are preserved**.

For `modeSum`, the program adds `uniqueColors[id]`, the original label for that ID, keeping tied-mode sums exact even though compression changed the IDs.

## 14. Edge Cases and Crucial Assumptions

### 14.1. Many Identical Colors

If all vertices share color c, inside `subtree(u)`:

```text
distinct[u] = 1
maxFrequency[u] = size[u]
modeSum[u] = c
```

Never `modeSum[u]=size[u]×c`; each tied mode label is added **once**.

### 14.2. All Colors Distinct

If every vertex has a unique color, inside `subtree(u)`:

```text
distinct[u] = size[u]
maxFrequency[u] = 1
modeSum[u] = sum of COLOR LABELS of vertices in subtree(u)
```

Since every color appears once, all tie at `max=1`.

### 14.3. Negative and Zero Colors

Labels `−1` or `0` are ordinary values. Never use `color==-1` as a “missing color” sentinel or `modeSum==0` to conclude data is empty. For example, two colors `−1` and `1` appearing twice each yield `modeSum=0` yet `distinct=2`, `maxFrequency=2`.

Coordinate compression handles labels as extreme as `Integer.MIN_VALUE` and `Integer.MAX_VALUE` without allocating a `freq` array indexed by raw color values.

### 14.4. Root and Edge Orientation

The input is an **undirected tree**. To define subtrees, pick an explicit root and determine `parent`/`children`. Never infer from input pair `(u,v)` that u is the parent.

If the root changes, a vertex's subtree can change, so `size`, `heavy`, `tin/tout`, and all answers **must be recomputed** or handled via specialized rerooting structures. The demo re-runs from root 2 to illustrate this.

### 14.5. Invalid Trees

The sack algorithm relies on u's child subtrees being **disjoint**. In a cyclic graph, there is no natural tree parent–child structure for all edges; counts could repeat or skip vertices. The code requires `n−1` edges, checks indices/self-loops, detects cycles, and verifies all n vertices are visited.

**`n−1` edges alone do not prove a graph is a tree**: one component can have a cycle while another vertex is isolated. Additional checks are mandatory.

### 14.6. Very Deep Trees and Memory Limits

Recursive DFS of depth n can overflow the Java call stack on path trees. The code uses `ArrayDeque` for both preorder DFS and sack frames, keeping depth in heap structures instead of the JVM call stack.

Memory remains O(n) on a tree, covering adjacency lists, `children`, `preorder`, `tin/tout`, `size/heavy`, compression tables, `freq`, output arrays, and stack frames. There is no need to keep giant map copies at every vertex.

### 14.7. Adapting to Queries Counting Colors Appearing Exactly k Times

If at each u you need “how many colors appear **exactly k times**,” maintain an array `countOfFrequency[f]` updated when adding color c:

```text
old = freq[c]

if old > 0:
    countOfFrequency[old]--

freq[c] = old + 1
countOfFrequency[old+1]++
```

When the sack holds `subtree(u)`, read `countOfFrequency[k]`. When clearing a subtree, reset both `freq` and the touched `countOfFrequency` entries, or use a timestamp/version trick to reset efficiently; never reset `freq` while forgetting the auxiliary array.

### 14.8. When Mode Sums Have Huge Labels

The code uses `int` original labels and `long` `modeSum`. There are at most n distinct colors, and the sum of distinct `int` values fits in `long` for practical Java array sizes; `Math.addExact` also catches overflows if the data model changes.

If color labels themselves are huge `long`s, the sum of multiple modes could overflow `long`; switch `modeSum` to `BigInteger` or validate ranges appropriately.

## 15. Common Mistakes

1. **Not picking a root before defining subtrees.** Undirected trees have no fixed parent/child notion until rooted.
2. **Picking heavy child by depth or color value.** Heavy is selected by **subtree size**.
3. **Setting leaf `size=0`** when size must include the vertex itself, corrupting heavy selection.
4. **Computing `size` at a parent before children's sizes are ready.** Must use postorder or reverse preorder.
5. **Processing the heavy child first and then a light child that clears.** The light child's clear wipes the kept heavy data.
6. **Passing `keep=false` to the heavy child.** Fails to reuse the large sack and can degrade complexity.
7. **Passing `keep=true` to all light children.** Multiple branches coexist in the sack before merging, polluting counts and breaking the invariant.
8. **Forgetting to re-add light subtrees after keeping the heavy child.** Parent answers miss colors from small branches.
9. **Forgetting to add u's own color.** Leaves every subtree answer missing one vertex.
10. **Forgetting to clear when `keep=false`.** Previous branch data leaks into the next branch.
11. **Deleting colors individually without updating `maxFrequency/modeSum`.** Individual deletions require full maintenance; this algorithm only wipes whole sacks.
12. **Clearing by setting `freq` to 0 while the sack still contains vertices outside `subtree(u)`.** Wipes occurrences of that color in other branches.
13. **Clearing all K colors on every light subtree without accounting for cost.** Destroys O(n log n) when K is large; scan only the subtree's Euler interval.
14. **Using BFS order instead of DFS preorder for `[tin,tin+size)`.** Subtree vertices can be interleaved, adding/clearing wrong nodes.
15. **Forgetting the right bound is exclusive.** The interval is `[tin,tout)` with `tout=tin+size`; reaching `tout` bleeds into another branch.
16. **Re-adding the heavy subtree during the merge phase.** Double-counts every vertex in the heavy branch.
17. **Summing `distinct` counts of children instead of merging frequencies.** Colors appearing in multiple branches are counted multiple times.
18. **Summing `maxFrequency` of children.** Modes in different branches can be different colors and cannot be summed directly.
19. **Summing `modeSum` of children.** Frequencies at the parent must be summed across branches before picking winners.
20. **Confusing `modeSum` with the color sum of all vertices having a winning color.** `modeSum` adds **each mode label once**.
21. **Forgetting ties for highest frequency.** Must sum all labels achieving max.
22. **Summing compressed color IDs instead of original values in `modeSum`.** Wrong whenever original labels are not `0..K−1`.
23. **Using color 0 or `−1` as a “no color” sentinel.** Those can be valid input labels.
24. **Assuming `modeSum=0` means no colors.** Negative and positive colors can cancel; a single color 0 also sums to 0.
25. **Not checking duplicate edges, self-loops, cycles, and connectivity.** DSU-on-tree requires a tree.
26. **Treating `n−1` edges as sufficient proof of a tree.** A graph can have a cycle in one component and an isolated vertex.
27. **Forgetting to count the root in `preorder/size`.** Every subtree, especially the root's, must include u itself.
28. **Sorting adjacency lists without reversing when pushing to a LIFO stack.** Produces a different preorder; statistics stay valid, yet test output mismatches.
29. **Thinking changing heavy tie-breaking alters answers.** Only traversal order and work change; answers depend on vertex sets, not which tied child is heavy.
30. **Equating DSU-on-tree with Union-Find DSU.** Sack does not maintain partition components via `find/union`.
31. **Equating sack with heavy-light decomposition.** Both use the light-edge bound, yet target different queries and operations.
32. **Claiming O(n log n) when `ADD` uses an O(log n) structure without multiplying.** Total typically becomes O(n log² n).
33. **Using recursion on large path trees and ignoring `StackOverflowError`.** Use explicit stack frames.
34. **Allocating a new `HashMap` and scanning the whole subtree for every u.** Path trees degrade to O(n²).
35. **Compressing colors without keeping the reverse mapping to original labels.** Cannot recover exact `modeSum`.
36. **Testing only balanced trees, skipping path trees and star trees.** Those expose performance and clear-order bugs immediately.
37. **Not cross-checking against an oracle on small trees.** Keep/clear bugs often show up only when colors repeat across branches.
38. **Assuming static sack handles online color updates.** Interleaved updates and queries need a different approach.
39. **Using this algorithm for arbitrary path queries without reformulating.** Sack here answers subtrees, not `path(u,v)` directly.
40. **Confusing preprocessing time with per-query time.** This algorithm precomputes all answers in O(n log n), after which reading any u's answer from the array takes O(1).

## 16. Practice Exercises with Answers

**Exercise 1.** Give the definition of `subtree(u)` in a rooted undirected tree.

**Answer:** `u` and all descendants of `u` when edges are oriented outward from the root. A non-root vertex may lie in `subtree(u)` under one root and not under another.

**Exercise 2.** Why does `size[u]=1+Σsize[child]`?

**Answer:** The subtree of u consists of u itself plus the subtrees of its direct children, which are disjoint. Vertex count equals 1 plus the sum of child sizes.

**Exercise 3.** For the nine-vertex tree in Section 1, what are `size[0]`, `size[1]`, `size[2]`, and `size[5]`?

**Answer:** `9,3,5,3`.

**Exercise 4.** On the same tree, which vertices are `heavy[0]` and `heavy[2]`?

**Answer:** `heavy[0]=2` (`size=5` beats `size[1]=3`); `heavy[2]=5` (`size=3` beats `size[6]=1`).

**Exercise 5.** If two children tie in size, which one should be heavy?

**Answer:** Either can be chosen; the sample code picks the smaller ID for determinism. **Only one** child is heavy at each vertex; the other remains light.

**Exercise 6.** With colors `[2,1,2,1,3,2,3,3,2]`, what is `distinct` for the entire tree?

**Answer:** **3** distinct colors `{1,2,3}`.

**Exercise 7.** What is the maximum color frequency in the nine-vertex tree, and what is `modeSum`?

**Answer:** Color 2 appears 4 times, so `maxFrequency=4`, `modeSum=2`.

**Exercise 8.** Why can't `distinct[u]` be computed as `1+Σdistinct[child]`?

**Answer:** The same color can appear in multiple subtrees, so summing distinct counts double-counts shared colors. You must merge **color sets/frequencies**.

**Exercise 9.** If color 2 currently appears twice and color 3 once, how does `modeSum` change after adding color 3 and then color 2?

**Answer:** Initially 2; adding color 3 creates a tie, `modeSum=2+3=5`; adding color 2 makes color 2 uniquely max at 3, `modeSum=2`.

**Exercise 10.** When solving a light child with `keep=false`, can we skip recording answers for vertices inside that branch?

**Answer:** No. Always record all answers before clearing; `keep=false` only controls **whether temporary data is retained afterward**.

**Exercise 11.** Why must light children be processed before the heavy child?

**Answer:** Because light children clear the working data. Running a clearing light child after keeping the heavy child would erase the heavy data; running light children first guarantees the structure is empty when calling the heavy child.

**Exercise 12.** Given `preorder=[0,1,3,4,2,5,7,8,6]`, `tin[2]=4`, and `size[2]=5`, what are the vertices of `subtree(2)` in preorder?

**Answer:** Slice `[4,9)`, which is **`[2,5,7,8,6]`**.

**Exercise 13.** Why can't BFS order be used for `[tin,tin+size)` subtree intervals?

**Answer:** Level-order BFS can interleave vertices from other branches between descendants of a vertex, so a subtree need not form a contiguous range in BFS order.

**Exercise 14.** Prove every light child v of u satisfies `size[v] < size[u]/2`.

**Answer:** Let h be the heavy child. Since `size[h]≥size[v]` and `size[u]≥1+size[h]+size[v]`, we get `size[u]≥1+2size[v]`, hence `size[v]<(size[u])/2`.

**Exercise 15.** Why does any root→vertex path contain at most O(log n) light edges?

**Answer:** Each light edge shrinks subtree size by more than half; after k light edges, size is under `n/2ᵏ` yet at least 1, so `k=O(log n)`.

**Exercise 16.** Why is each vertex's color re-added at most O(log n) times in total?

**Answer:** A vertex is only re-added when it lies inside a light subtree of an ancestor; there are only O(log n) light edges along the root→vertex path.

**Exercise 17.** If each color addition is O(1) and whole subtrees clear along Euler ranges, what is DSU-on-tree complexity?

**Answer:** O(n log n) add/clear work and O(n) space after preprocessing. Color compression and adjacency sorting also stay within O(n log n) time.

**Exercise 18.** If each addition requires an O(log n) segment tree update, what does total time typically become?

**Answer:** O(n log² n) typical upper bound, because each vertex is added O(log n) times at O(log n) per add.

**Exercise 19.** If all vertices share color 7 and `subtree(u)` has 10 vertices, what are the three answers?

**Answer:** `distinct=1`, `maxFrequency=10`, `modeSum=7`; not 70.

**Exercise 20.** If the colors in a subtree are `−1,5,−1,5`, what is `modeSum`?

**Answer:** Both `−1` and `5` reach `maxFrequency=2`, so `modeSum=−1+5=4`.

**Exercise 21.** If a subtree contains a single vertex of color 0, does `modeSum=0` mean empty data?

**Answer:** No. `distinct=1`, `maxFrequency=1`, and `modeSum=0` because the color value is 0.

**Exercise 22.** Reroot the nine-vertex tree from 0 to 2; does `subtree(0)` still contain the entire tree?

**Answer:** No. Under root 2, `subtree(0)` is `{0,1,3,4}`, size 4. You must recompute `size`, `heavy`, and answers for the new root.

**Exercise 23.** Is DSU-on-tree the same as Union-Find DSU?

**Answer:** No. Sack retains the heavy branch's counters and re-adds light branches on a rooted tree; Union-Find manages partition components with `find/union`.

**Exercise 24.** A problem asks for the sum of node values in subtrees alongside point updates to node values. Must you use sack?

**Answer:** No. For simple sums, flattening subtrees with DFS preorder and using a Fenwick or segment tree for point updates and range sums is generally better suited.

**Exercise 25.** In an `n=5` star rooted at its center, all leaves have `size=1`. Which leaf should be chosen heavy?

**Answer:** Any leaf; the code picks the smallest-ID leaf. The rest are light, and total add/clear cost remains linear in this example.

**Exercise 26.** Why is clearing by zeroing `freq` for colors in the subtree safe in the sample code?

**Answer:** Because right before clearing, the invariant guarantees the sack holds **exactly** that subtree and no outside vertices. Zeroing all colors in that subtree and resetting stats leaves the sack empty, with no mid-clear queries.

**Exercise 27.** To count colors appearing **exactly k times** per subtree, what must be added?

**Answer:** Maintain `countOfFrequency` (or equivalent), updating as `freq` changes; when clearing, also reset touched auxiliary entries. You cannot deduce the count for frequency k from `maxFrequency` alone.

**Exercise 28.** For `n=0`, what root does the program require?

**Answer:** By the demo API convention, `root=−1`, empty `edges` and `colors`, returning empty arrays.

## 17. Quick Reference

| Topic | Formula / Rule |
| --- | --- |
| Subtree size | `size[u] = 1 + Σsize[child]` |
| Heavy child | Child with maximum `size`, break ties consistently |
| Light child | Any child other than heavy |
| Preorder preprocessing | Parent before child, finish each branch before siblings |
| Subtree interval of u | `[tin[u], tin[u]+size[u])` |
| Light children | `SOLVE(v,false)` first |
| Heavy child | `SOLVE(heavy[u],true)` afterward |
| Merge at u | Re-add **only light subtrees**, then add u |
| Record answers | When sack holds exactly `subtree(u)` |
| `keep=false` | Clear entire sack after recording answers |
| Counting `distinct` | Increment when color `freq` goes `0→1` |
| New `max` | If new `freq` exceeds old `max`, set `modeSum` = that color |
| Tied `max` | If new `freq` equals old `max`, add original color to `modeSum` |
| Keeping data safely | Never clear heavy data after keeping it |
| Light edges on root→vertex path | O(log n) |
| Total vertex additions/clears | O(n log n) |
| Time with O(1) `freq[]` | **O(n log n)** |
| Space | **O(n)** |
| Online color updates supported? | Not directly in this static sack version |
| Solves `path(u,v)` directly? | No; this is a subtree algorithm |

## Conclusion

**Merging subtree information and keeping the heavy child's data** exploits a strong structural property of trees: every vertex can select one **heavy child**, and every **light edge** crossed along a root-to-vertex path halves the subtree size.

Consequently, by **retaining the heavy branch's data**, solving light branches with `keep=false`, and then **re-adding** light branches, each vertex is added and cleared only O(log n) times. With O(1) color updates, frequency statistics for **all subtrees** are computed in **O(n log n)** total time and **O(n)** space.

The two easiest mistakes are **breaking the light-before-heavy order** and **clearing when the sack does not hold solely the target subtree**. DFS preorder intervals `[tin,tout)` make adding and clearing whole subtrees clean without messy adjacency re-traversals. Once the keep/clear invariant is clear, the sack pattern extends naturally to many frequency, distinct-count, and mode problems on trees.
