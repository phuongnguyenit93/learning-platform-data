# Changing Representation to Make Problems Easier to Solve

> **Chapter:** Algorithm Design  
> **Topic:** Choosing and transforming representations of data, states, or relationships to expose useful structure, enabling algorithms that are correct, verifiable, and suited to real-world resource budgets.

A library holds one million book titles. Users continuously send book codes to look up corresponding book titles.

If records are stored in an **unsorted list**, each lookup may scan nearly one million entries. Yet if you build a **lookup table mapping book codes to records**, most lookups access entries directly by key without scanning from the start.

The business problem **does not change**: we still must find the right book by code. What changed is **how the information is represented** and which algorithmic operations that representation supports.

This is a major algorithm design strategy:

> **Sometimes the best solution is not writing a cleverer loop, but re-representing the problem so the needed operation becomes simple.**

Representation transformations include sorting data, indexing, grouping by key, prefix sums, difference arrays, coordinate compression, half-open intervals, modeling relationships as graphs, or making business constraints explicit as states. Still, a transformation helps only when it **preserves essential semantics** and its conversion cost fits the workload.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **problem**, **problem representation**, **data structure**, and **algorithm**.
2. Identify what information must be preserved when converting from the original representation to a new one.
3. Apply hash tables, sorting, prefix sums, difference arrays, coordinate compression, half-open intervals, and graphs to simplify suitable problems.
4. Analyze **preparation – query – update – storage** costs rather than looking at a single operation in isolation.
5. Provide correctness arguments, counterexamples, and edge cases for a transformation.
6. Recognize when a transformation loses information, alters semantics, or drifts out of sync when data updates.
7. Connect this strategy to search, operating systems, networks, databases, and production software.

## 2. The Problem Is Not Identical to Its Representation

Distinguish four layers:

| Layer | Role | Example |
| --- | --- | --- |
| **Problem** | Question to answer per specification. | “Find the book with code `000127`.” |
| **Input data** | Information on which the problem is posed. | Book records, IDs, titles, available copies. |
| **Representation** | How information is encoded and organized. | List, hash map, sorted array, index tree. |
| **Algorithm** | Procedure operating on the representation to compute output. | Linear scan, hash lookup, binary search. |

A representation **does not solve a problem by itself**. For example, building a hash map makes sense only if keys, duplicate-key policy, and update rules are properly defined. Conversely, an algorithm completely valid on a sorted array can be **wrong** on an unsorted list.

### 2.1. The “Transform – Solve – Interpret” Model

We can illustrate the strategy:

```mermaid
flowchart LR
    A["Original data or problem"] --> B["Transform representation"]
    B --> C["Suitable representation"]
    C --> D["Algorithm on new representation"]
    D --> E["Interpret or map result back"]
    E --> F["Result per original spec"]
```

Let \(x\) be the original input, \(T(x)\) the transformed representation, \(A\) the algorithm running on the new representation, and \(R\) the step mapping results back to original semantics.

The general correctness requirement is:

\[
\boxed{R(A(T(x)))\ \text{satisfies the original specification on }x.}
\]

When the problem defines a unique target function \(F(x)\), we can state even more strictly:

\[
R(A(T(x)))=F(x)
\]

for all \(x\) in the valid domain.

Not every transformation needs to **reconstruct all original data**. For example, if you only need to know whether two elements share a code, a set of keys suffices. But if you must return **book title and original index**, the representation must retain or allow looking up those details.

### 2.2. Correctness Relative to the Question Being Solved

Distinguish two levels of preservation:

- **Data preservation:** original data can be reconstructed fully from the new representation, if required.
- **Answer preservation:** the representation still answers the **defined queries** accurately, even if irrelevant details were dropped.

For example, turning list `[4, 2, 4]` into set `{2, 4}` preserves the answer to “does 4 appear?”, yet **loses the occurrence count** of 4, order, and original positions. That transformation works for **membership** queries, yet fails for counting frequencies or finding the second element.

Before picking a representation, ask: **Which properties must the problem observe?**

## 3. Why Changing Representation Makes Algorithms Easier

Some operations are hard only because raw data hides the relationship the algorithm needs:

| Initial Data | Useful Transformation | Operation Made Easy |
| --- | --- | --- |
| Records unindexed by ID | Map `id → record` | Exact key lookup. |
| Unordered sequence of values | Sorting | Binary search, two pointers, grouping duplicates. |
| Number array with many range-sum queries | Prefix sums | Range sum computed by subtracting two values. |
| Many range-add operations | Difference array | Record endpoint deltas, reconstruct array once at the end. |
| Huge integer coordinates with few distinct values | Coordinate compression | Use compact array/tree indices. |
| Ambiguous interval endpoints | Half-open intervals `[start, end)` | Clean boundaries and adjacent non-overlapping ranges. |
| List of before/after constraints | Directed graph | Topological sorting, dependency cycle detection. |
| Small set of independent boolean flags | Bitmask | Check and combine flags via bitwise operations. |

A transformation can raise **preparation cost** while slashing **cost across many subsequent queries**. Hence optimization cannot ignore query counts and update frequency.

## 4. Method for Designing a Representation Transformation

Before coding, follow six steps:

1. **Specify the query or decision required.** E.g., exact book lookup by code, not fuzzy title search.
2. **Locate the expensive operation.** Is every query scanning the whole list, recomputing sums, or re-solving a known relation?
3. **Find hidden structure.** Do keys uniquely identify items, is there an ordering, additive accumulation, hierarchy, or precedence constraints?
4. **Pick the new representation.** Hash map, sorted sequence, prefix sums, graph, etc.
5. **Prove what is preserved and what is lost.** Retain original indices or reverse mappings if needed.
6. **Compare total cost and test edge cases.** Account for setup, updates, memory, duplicates, and malformed inputs.

A transformation that looks **tidy on paper** is not always efficient. Sorting \(n\) elements to search **once** usually costs more than one linear scan; yet across thousands of searches, sorting cost amortizes over many lookups.

## 5. Example 1 — From a List of Books to a Lookup Map

### 5.1. Initial Representation: List of Records

Suppose every book has a unique code:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Sach:
    ma: str
    ten: str
    so_ban_con: int


danh_muc = [
    Sach("000127", "Tư duy tính toán", 3),
    Sach("000128", "Thuật toán căn bản", 2),
    Sach("000129", "Cơ sở dữ liệu", 0),
]


def tim_tuyen_tinh(sach_list: list[Sach], ma: str) -> Sach | None:
    for sach in sach_list:
        if sach.ma == ma:
            return sach
    return None


assert tim_tuyen_tinh(danh_muc, "000128") == danh_muc[1]
assert tim_tuyen_tinh(danh_muc, "999999") is None
```

With \(n\) records, linear search takes up to \(O(n)\) comparisons in the worst case. Across \(q\) independent lookups, cost reaches \(O(qn)\).

### 5.2. New Representation: `code → record`

Convert the list into a dictionary:

```python
def tao_chi_muc(sach_list: list[Sach]) -> dict[str, Sach]:
    chi_muc: dict[str, Sach] = {}

    for sach in sach_list:
        if sach.ma in chi_muc:
            raise ValueError(f"Duplicate book code: {sach.ma}")
        chi_muc[sach.ma] = sach

    return chi_muc


chi_muc = tao_chi_muc(danh_muc)
assert chi_muc.get("000128") == danh_muc[1]
assert chi_muc.get("999999") is None
assert chi_muc["000127"].ma == "000127"
```

**Why is this better for many queries?** A hash-based dictionary typically supports key lookup in **\(O(1)\) expected or average time under standard hashing assumptions**. Do not claim \(O(1)\) as an unconditional worst-case bound in all scenarios.

| Approach | Preparation | Exact Lookup | Auxiliary Memory |
| --- | --- | --- | --- |
| Scan list | No separate index needed | \(O(n)\) worst case | \(O(1)\) per scan. |
| Build hash table | \(O(n)\) expected | \(O(1)\) expected | \(O(n)\) for the index. |

Across \(q\) queries, scanning costs \(O(qn)\) worst case; indexing costs **expected** \(O(n+q)\), excluding rebuilding or syncing when the catalog changes.

### 5.3. Index Invariant

For correctness, maintain:

\[
\forall s\in\text{catalog}:\ \text{index}[s.ma]=s.
\]

When codes are unique, querying by code on either representation returns the **exact same record**, or both report not found.

If raw data contains **duplicate codes**, inserting into a dict silently lets later records **overwrite** earlier ones. The indexing function above explicitly raises an error to avoid changing semantics silently. If business rules allow multiple books per code, map `code → list of records` instead of `code → single record`.

**Identifiers are strings:** `"000127"` must not be converted into integer 127 when leading zeros carry identity meaning. Bad key normalization causes collisions, making lookups fast yet **wrong**.

### 5.4. Maintenance Cost of the New Representation

When books are added, deleted, or re-coded, the index must stay in sync with the authoritative data. Updating the list without updating the index causes lookups by old codes to return stale results.

In multi-user apps, out-of-sync dual copies can cause **one user to see new data while another sees stale data**. Depending on architecture, you need transactions, locks, versioning, update events, or explicit consistency policies.

## 6. Example 2 — Sorting Reveals Order and Enables Two Pointers

**Sorting** does more than tidy displays. Once ordered, data lets us **eliminate many candidates without inspecting them directly**.

### 6.1. Two-Number Target Sum

Input: integer array `a` and integer `target`. Find **two distinct indices** \(i\ne j\) such that:

\[
a_i+a_j=\text{target}.
\]

Brute force checks all index pairs in \(O(n^2)\) worst-case time.

After **sorting `(value, original_index)` pairs**, we can apply two pointers:

```python
def tim_cap_hai_con_tro(
    a: list[int], target: int
) -> tuple[int, int] | None:
    da_sap = sorted((gia_tri, i) for i, gia_tri in enumerate(a))
    left, right = 0, len(da_sap) - 1

    while left < right:
        tong = da_sap[left][0] + da_sap[right][0]

        if tong == target:
            return da_sap[left][1], da_sap[right][1]
        if tong < target:
            left += 1
        else:
            right -= 1

    return None


a = [8, 3, 5, 1, 5]
cap = tim_cap_hai_con_tro(a, 10)
assert cap is not None
assert cap[0] != cap[1]
assert a[cap[0]] + a[cap[1]] == 10
assert tim_cap_hai_con_tro([1, 2, 3], 100) is None
```

### 6.2. Why Is Moving the Pointers Correct?

Let \(x\) be the smallest remaining value (left) and \(y\) be the largest remaining value (right).

- If \(x+y<target\), pairing \(x\) with **any remaining value \(\le y\)** also falls short. Hence no valid solution uses the current left position; advancing `left` is safe.
- If \(x+y>target\), pairing \(y\) with **any remaining value \(\ge x\)** also overshoots. Hence no valid solution uses the current right position; decrementing `right` is safe.
- If the sum equals target, the two distinct pointers locate a valid pair.

This relies on **non-decreasing order**. Skipping the sort breaks pointer elimination.

### 6.3. Cost and Information to Retain

Sorting takes \(O(n\log n)\) under standard comparison sorts; the two-pointer scan takes \(O(n)\). Because we keep `(value, original_index)` pairs, this version uses \(O(n)\) auxiliary memory.

Sorting only raw values and discarding original indices still finds **two values**, yet loses the ability to return original indices per specification. Retaining indices **preserves the information needed to interpret results**.

### 6.4. Same Problem, Potentially Better Representation

If you only need one pair summing to target, a **hash map** solves it in \(O(n)\) expected time without sorting:

```python
def tim_cap_bang_bam(
    a: list[int], target: int
) -> tuple[int, int] | None:
    da_gap: dict[int, int] = {}

    for j, gia_tri in enumerate(a):
        can = target - gia_tri
        if can in da_gap:
            return da_gap[can], j
        da_gap.setdefault(gia_tri, j)

    return None


cap = tim_cap_bang_bam([5, 5], 10)
assert cap == (0, 1)
```

Comparison:

| Approach | Time | Auxiliary Memory | Key Notes |
| --- | --- | --- | --- |
| Check all pairs | \(O(n^2)\) | \(O(1)\) | Simple, needs no extra structure. |
| Sort + two pointers | \(O(n\log n)\) | \(O(n)\) when storing original indices | Relies on order; helps multiple order-based queries. |
| Hash map | \(O(n)\) expected | \(O(n)\) | Looks up complement `target - value`; no sort needed. |

No single representation wins for every requirement. If the problem also asks to **list pairs in order** or serve many order queries, sorting helps; for a single pair lookup, a hash map is convenient.

## 7. Example 3 — From Range Sums to Prefix Sums

Consider array \(a=[a_0,a_1,\ldots,a_{n-1}]\). Answer many queries:

> “What is the sum of elements from index \(l\) up to (but excluding) index \(r\)?”

That is:

\[
\operatorname{sum}(l,r)=\sum_{i=l}^{r-1}a_i,
\qquad 0\le l\le r\le n.
\]

Scanning `[l, r)` on every query can take \(O(n)\) time per query. We can **re-represent the array as cumulative sums**.

### 7.1. Building the Prefix Sum Array

Define \(P\) of length \(n+1\):

\[
P_0=0,\qquad
P_{i+1}=P_i+a_i.
\]

Hence:

\[
P_k=\sum_{i=0}^{k-1}a_i.
\]

Example with \(a=[3,-2,5,1]\):

| Index \(k\) | \(P_k\) | Meaning |
| ---: | ---: | --- |
| 0 | 0 | Sum of empty prefix. |
| 1 | 3 | Sum of `[3]`. |
| 2 | 1 | Sum of `[3, -2]`. |
| 3 | 6 | Sum of `[3, -2, 5]`. |
| 4 | 7 | Sum of `[3, -2, 5, 1]`. |

### 7.2. Turning Range Queries into Subtraction

We have:

\[
P_r=\sum_{i=0}^{r-1}a_i,\qquad
P_l=\sum_{i=0}^{l-1}a_i.
\]

Subtracting:

\[
\boxed{\operatorname{sum}(l,r)=P_r-P_l.}
\]

Elements before \(l\) appear in **both** sums and cancel out. This works even when the array contains negative numbers; no non-negativity assumption is needed.

```python
def tao_tong_tien_to(a: list[int]) -> list[int]:
    p = [0]
    for x in a:
        p.append(p[-1] + x)
    return p


def tong_doan(p: list[int], l: int, r: int) -> int:
    if not (0 <= l <= r < len(p)):
        raise IndexError("Invalid interval [l, r)")
    return p[r] - p[l]


a = [3, -2, 5, 1]
p = tao_tong_tien_to(a)
assert p == [0, 3, 1, 6, 7]
assert tong_doan(p, 1, 3) == 3   # -2 + 5
assert tong_doan(p, 0, 4) == 7
assert tong_doan(p, 2, 2) == 0   # Empty range
```

### 7.3. Benefits and Limits

| Approach | Preparation | One Range Query | Auxiliary Memory |
| --- | --- | --- | --- |
| Sum range directly | None | \(O(r-l)\), up to \(O(n)\) | \(O(1)\) |
| Prefix sums | \(O(n)\) | \(O(1)\) | \(O(n)\) |

For \(q\) queries on **immutable data**, prefix sums cost \(O(n+q)\), compared to up to \(O(qn)\) when scanning each range from scratch.

**However, if one element \(a_i\) changes**, every subsequent prefix sum may need updating. A single point update can cost \(O(n)\) with a plain array. If **updates and queries interleave frequently**, consider a Fenwick tree or segment tree, which commonly support both in \(O(\log n)\).

Changing representation means **trading cost across operation types**, not making every operation fast simultaneously.

### 7.4. Floating-Point Numbers and Fixed-Width Integers

Prefix sums over floating-point numbers can suffer **rounding error**, especially when subtracting two large nearly equal sums. With fixed-width integers, cumulative sums can **overflow** the representable range.

Even when a formula is mathematically exact, pick numeric types and precision rules matching the specification. For currency, systems often prefer integer minor units or decimal types with explicit rounding rules.

## 8. Example 4 — Difference Arrays Simplify Range Updates

Now flip the problem: instead of many range sum queries, we receive many updates:

> “Add \(\Delta\) to all elements in range \([l,r)\).”

Updating every element per request can take \(O(n)\) per update. Yet if we **only need the final array after all updates complete**, we can record changes solely at the **two boundaries**.

### 8.1. Difference Representation

Define difference array \(D\) such that:

\[
D_0=a_0,\qquad D_i=a_i-a_{i-1}\quad(i\ge1).
\]

Adding \(\Delta\) across \([l,r)\) cancels out inside the interior of consecutive differences. We only apply:

\[
D_l\mathrel{+}=\Delta,\qquad
D_r\mathrel{-}=\Delta
\]

using a sentinel slot at index \(n\) for the right boundary.

After all updates, taking the **cumulative sum of \(D\)** reconstructs every position's final value.

### 8.2. Python Implementation for Batch Range Updates

Example starting from an all-zero array:

```python
def cap_nhat_doan_hang_loat(
    n: int, thao_tac: list[tuple[int, int, int]]
) -> list[int]:
    if n < 0:
        raise ValueError("n must be non-negative")

    d = [0] * (n + 1)
    for l, r, delta in thao_tac:
        if not (0 <= l <= r <= n):
            raise IndexError("Invalid interval [l, r)")
        d[l] += delta
        d[r] -= delta

    ket_qua: list[int] = []
    dang_co = 0
    for i in range(n):
        dang_co += d[i]
        ket_qua.append(dang_co)
    return ket_qua


assert cap_nhat_doan_hang_loat(
    5,
    [(1, 4, 3), (2, 5, 2)],
) == [0, 3, 5, 5, 2]
```

The two updates trace as:

```text
Initial:          [0, 0, 0, 0, 0]
Add 3 to [1,4):   [0, 3, 3, 3, 0]
Add 2 to [2,5):   [0, 3, 5, 5, 2]
```

For \(m\) operations, total cost is \(O(m+n)\): each update modifies two endpoints, and one final scan builds the output.

**Condition to apply:** this shines when **batching all updates before reading outputs**. If queries must be answered immediately after *every* update, you need another data structure or a coordinated update/query strategy.

## 9. Example 5 — Coordinate Compression: Rank Instead of Absolute Magnitude

Suppose we need to track events at integer IDs:

```text
1_000_000_000, -5, 42, 1_000_000_000
```

Allocating an array indexed up to the largest ID would waste massive memory and fail on negative indices. Yet if the problem only cares about **equality or relative ordering**, replace each value with its **rank** among distinct sorted values.

### 9.1. Coordinate Compression Algorithm

1. Collect all appearing values.
2. Remove duplicates.
3. Sort ascending.
4. Assign ranks \(0,1,\ldots,k-1\).
5. Map each original value to its rank, retaining the inverse table if needed.

```python
def nen_toa_do(
    gia_tri: list[int],
) -> tuple[list[int], list[int]]:
    cac_gia_tri_khac_nhau = sorted(set(gia_tri))
    thu_hang = {
        x: i for i, x in enumerate(cac_gia_tri_khac_nhau)
    }
    da_nen = [thu_hang[x] for x in gia_tri]
    return da_nen, cac_gia_tri_khac_nhau


du_lieu = [1_000_000_000, -5, 42, 1_000_000_000]
da_nen, bang_giai_ma = nen_toa_do(du_lieu)
assert da_nen == [2, 0, 1, 2]
assert bang_giai_ma == [-5, 42, 1_000_000_000]
assert [bang_giai_ma[i] for i in da_nen] == du_lieu
```

### 9.2. What Does the Transformation Preserve and Lose?

For values \(x,y\) in the compressed set:

\[
x=y\iff rank(x)=rank(y)
\]

and:

\[
x<y\iff rank(x)<rank(y).
\]

Thus **equality and ordering** are preserved.

However, **arithmetic distances are NOT preserved**. For instance:

\[
42-(-5)=47,\qquad rank(42)-rank(-5)=1.
\]

You cannot subtract ranks to recover original gaps. If the problem needs **day differences**, **geometric distances**, **monetary amounts**, or **interval lengths**, preserve original values or auxiliary mapping tables.

### 9.3. Cost and Changing Data

For \(n\) input values, compression usually takes \(O(n\log n)\) time for sorting and \(O(n)\) memory. Afterward, arrays only need size equal to **distinct value count** rather than maximum magnitude.

If a new value is inserted between two existing ones, subsequent ranks **can shift**. Coordinate compression works best when all coordinates are known offline; dynamic workloads need re-mapping strategies or ordered key structures.

## 10. Example 6 — Standardizing Intervals into Half-Open Form

A frequent bug in room scheduling or index ranges is inconsistency over **whether the right endpoint is included**.

Two conventions:

- `[l, r]`: includes both `l` and `r`.
- `[l, r)`: includes `l` but **excludes `r`**.

For discrete integer indices, closed `[l, r]` converts to half-open:

\[
[l,r]\longleftrightarrow[l,r+1).
\]

This conversion is safe only when \(r+1\) stays within valid representable bounds and units are **discrete integer steps**. Never blindly apply `r+1` to continuous timestamps or integers near overflow.

### 10.1. Why Half-Open Intervals Are Usually Easier to Work With

- Length of an index segment is simply \(r-l\).
- An empty segment has `l == r`.
- Consecutive segments `[0, 3)` and `[3, 7)` **do not overlap**, despite sharing boundary 3.
- An entire array of length \(n\) is cleanly `[0, n)`.

This convention appears in Python slicing, prefix sum queries, and many range APIs.

### 10.2. Room Booking Schedule Example

Represent each session as **start inclusive, end exclusive**:

```text
Session A: [09:00, 10:00)
Session B: [10:00, 11:00)
```

They do not conflict because A finishes right when B starts. Two **non-empty** half-open intervals \([a,b)\) and \([c,d)\) overlap if and only if:

\[
\boxed{\max(a,c)<\min(b,d).}
\]

In production calendars, specify time zones, timestamp granularity, and end-boundary semantics; not all domains treat back-to-back events sharing a timestamp as conflict-free.

## 11. Example 7 — Turning Dependency Rules into a Graph

A curriculum specifies:

- You must take “Logic” before “Algorithms.”
- You must take “Data Structures” before “Algorithms.”
- “Data Structures” and “Logic” need no relative ordering.

From natural-language rules, construct a **directed graph**:

- **Vertices:** each course.
- **Edge \(u\to v\):** must finish \(u\) before starting \(v\).

```mermaid
flowchart LR
    L["Logic"] --> A["Algorithms"]
    D["Data Structures"] --> A
```

Once represented as a graph, “find a valid study order” becomes **topological sorting**.

### 11.1. Topological Sort via In-Degree

The **in-degree** of a vertex is the count of incoming edges. Courses with in-degree 0 have no remaining uncompleted prerequisites.

```python
from collections import deque


def sap_xep_phu_thuoc(
    mon_hoc: list[str],
    dieu_kien: list[tuple[str, str]],
) -> list[str]:
    # (truoc, sau) means truoc must finish before sau.
    if len(set(mon_hoc)) != len(mon_hoc):
        raise ValueError("Course names must be unique")

    ke = {mon: [] for mon in mon_hoc}
    bac_vao = {mon: 0 for mon in mon_hoc}

    for truoc, sau in dieu_kien:
        if truoc not in ke or sau not in ke:
            raise ValueError("Edge references non-existent course")
        ke[truoc].append(sau)
        bac_vao[sau] += 1

    cho = deque(mon for mon in mon_hoc if bac_vao[mon] == 0)
    ket_qua = []

    while cho:
        mon = cho.popleft()
        ket_qua.append(mon)

        for mon_sau in ke[mon]:
            bac_vao[mon_sau] -= 1
            if bac_vao[mon_sau] == 0:
                cho.append(mon_sau)

    if len(ket_qua) != len(mon_hoc):
        raise ValueError("Constraints form a cycle")
    return ket_qua


mon_hoc = ["Logic", "Data Structures", "Algorithms"]
dieu_kien = [
    ("Logic", "Algorithms"),
    ("Data Structures", "Algorithms"),
]
assert sap_xep_phu_thuoc(mon_hoc, dieu_kien) == [
    "Logic", "Data Structures", "Algorithms"
]
```

### 11.2. Invariant and Infeasibility Condition

When popping an in-degree-0 vertex, no prerequisite edges from **unprocessed vertices** point into it. Appending it to the output cannot violate any precedence rule.

If unprocessed vertices remain yet **no vertex has in-degree 0**, the remaining finite subgraph must contain a cycle. For example:

```text
Logic → Algorithms → Logic
```

No linear ordering satisfies both prerequisites. The graph representation detects **contradictory requirements** rather than wasting effort testing course permutations.

With adjacency lists, this takes \(O(V+E)\) time and \(O(V+E)\) space, where \(V\) is course count and \(E\) is prerequisite edge count.

### 11.3. Picking the Graph Representation Matching Queries

| Representation | Typical Memory | Check One Edge | Iterate Neighbors |
| --- | --- | --- | --- |
| **Adjacency list** | \(O(V+E)\) | May scan neighbor list. | Fast on sparse graphs. |
| **Adjacency matrix** | \(O(V^2)\) | \(O(1)\) direct index lookup. | Typically scans \(O(V)\) entries per vertex. |
| **Adjacency set** | \(O(V+E)\) entries | \(O(1)\) expected lookup via hash set. | Iterates existing neighbors. |

Representing relations as graphs works only when **edge direction, multiplicity, entities, and semantics** are clear. “Follows” is directed; “mutual friends” may be undirected; “can access” often requires extra permission and state rules.

## 12. Example 8 — Bitmasks for Small Permission Sets

If a system has \(k\) independent binary attributes, each corresponds to a **bit position**. Permissions `{read, write, delete}` encode cleanly in three bits:

```text
Read:         001
Write:        010
Delete:       100
Read + write: 011
All:          111
```

### 12.1. Bitwise Implementation

```python
DOC = 1 << 0
GHI = 1 << 1
XOA = 1 << 2

quyen = DOC | GHI

assert (quyen & DOC) != 0
assert (quyen & GHI) != 0
assert (quyen & XOA) == 0

# Grant delete permission:
quyen |= XOA
assert quyen == 0b111

# Revoke write permission:
quyen &= ~GHI
assert quyen == 0b101
```

A set of \(k\) independent permissions has \(2^k\) combinations. Bitmasks compact the representation and enable fast bitwise checks and unions.

**Limit:** when permissions depend on context (“can edit only documents authored by self,” “read-only once locked”), bitmasks **cannot express the full policy alone**. Authoritative components must still verify identity, resource ownership, state, and business rules. Never equate encoding flags as integers with system security.

## 13. Transformations Do Not Always Preserve All Information

A transformation can be:

- **Invertible** per spec: original data can be reconstructed completely from the new representation.
- **Lossy yet sufficient for queries:** drops details irrelevant to the specified questions.
- **Critically lossy:** loses information needed to answer original requirements.

Examples:

| Transformation | Preserved Information | What Can Be Lost |
| --- | --- | --- |
| Sort list of numbers | Multiset of values and ordering relation. | Original positions, unless indices are retained. |
| List → set | Membership, distinct values. | Multiplicities and order. |
| List → single-record-per-key hash map | Key lookup when keys are unique. | Duplicate-key records if overwritten. |
| Sequence → prefix sums | Can recover \(a_i=P_{i+1}-P_i\) in exact arithmetic. | Values preserved, though overflow/rounding possible in implementations. |
| Values → ranks | Equality and ordering. | Distances and absolute magnitudes if value table dropped. |
| Strings → lowercase / normalized | Convenient for certain text matching. | Case distinction or other distinctions removed by normalization. |

### 13.1. Normalization Is Not Arbitrary Deletion of Information

Consider two user IDs `"AbC"` and `"abc"`. If the system specifies **case-insensitive** IDs, normalizing case fits. Yet if IDs are **case-sensitive**, merging them destroys user distinction.

With Vietnamese and Unicode, visually identical strings can have different Unicode code-point sequences. Canonical normalization like NFC unifies **canonically equivalent** forms. Yet lowercasing, stripping accents, removing whitespace, or casting IDs to integers **does not always preserve identity**.

For instance, `"Hoa"` and `"Hòa"` are not the same name in every domain. Accent stripping aids fuzzy search, yet must not blindly serve as a **unique primary identifier**.

A solid design pattern:

1. Keep the **authoritative original value**.
2. Derive a **normalized search key** per documented rules.
3. Define collision handling when multiple originals share a search key.
4. Serve results matching the contract—“exact match,” “case-insensitive,” or “fuzzy”—without mixing modes.

### 13.2. Floating Point and Currency

Converting currency prices to binary floats introduces representation drift on decimals. For exact addition/subtraction in minor units, use **integers counting cents/minor units** or a decimal type with explicit rounding rules.

For example, converting `12.50` currency units into `1250` minor units is a useful transformation **once conversion factor and precision are fixed**. Not all currencies share the same decimal places; conversion rules must come from requirements.

## 14. Costs of Building, Querying, and Updating Representations

Choosing a representation by looking only at **one query's** complexity is a common mistake. Evaluate the full lifecycle.

A simple qualitative cost model:

\[
C_{\text{total}} =
C_{\text{build}}+
q\,C_{\text{query}}+
u\,C_{\text{update}}+
C_{\text{maintain/recover}},
\]

where \(q\) is query count and \(u\) is update count. Treat this **qualitatively**: terms vary with workload, data distribution, and hardware; do not blindly add heterogeneous terms without unifying units.

### 14.1. Illustrative Cost Comparison

Given \(n\) records and \(q\) lookups by code:

- Linear scan: worst case roughly \(q\cdot n\) key comparisons.
- Hash map: expected \(O(n)\) build, expected \(O(1)\) per lookup, expected \(O(n+q)\) total.
- Sort once + binary search: roughly \(O(n\log n+q\log n)\) with sorted random-access storage.

Yet if every single insertion forces rebuilding the whole table or array, gains vanish. An **incrementally updated** hash table gives good amortized insert/delete by key; a sorted array may shift \(O(n)\) elements per insertion.

### 14.2. Memory and System Resources Are Constraints Too

An auxiliary index speeds up queries at the cost of RAM or disk space. On memory-tight devices, scanning a small array can be more practical than maintaining multiple indexes.

A hash map storing one million string keys consumes much more RAM than just the **raw character bytes** due to object headers, references, hash buckets, and allocator overhead. Big-O gives asymptotic scaling, not byte counts in production.

### 14.3. Dynamic or Static Queries?

| Scenario | Representation to Consider |
| --- | --- |
| Mostly static data, many range-sum queries | Prefix sums. |
| Many range-add updates, read only at the end | Difference array. |
| Interleaved point updates and range sums | Fenwick tree or segment tree per spec. |
| Many exact-key lookups | Hash table or suitable index. |
| Many value-range queries | Ordered structure or tree index. |
| Frequently changing sort order | Structure supporting ordered updates instead of re-sorting from scratch. |
| Dependencies and path queries | Graph and appropriate traversal algorithms. |

No single structure optimizes every operation, data shape, and environment simultaneously.

## 15. Connections to Databases, Operating Systems, and Networks

### 15.1. Databases: Indexes Are Auxiliary Representations

A relational table stores rows under DBMS rules. If queries frequently run:

```sql
SELECT title
FROM books
WHERE book_code = '000127';
```

an **appropriate index on `book_code`** helps locate matching rows without scanning the entire table, depending on execution plan, row count, key selectivity, and index type.

```sql
CREATE INDEX idx_books_code ON books(book_code);
```

This shows common SQL syntax; creating production indexes must consider the DBMS engine, duplicate keys, and deployment impact. **Indexes accelerate reads at the expense of storage and write-maintenance overhead.**

If `book_code` must be unique, enforce a uniqueness constraint at the authoritative store; a plain lookup index alone does not guarantee uniqueness.

For queries like “how many books were borrowed in the last 30 days?”, auxiliary representations include time indexes, rollups, or precomputed summary tables. Any precomputed summary must stay updated upon new checkouts, cancellations, or historical edits.

### 15.2. Operating Systems: Data Structures Dictate Dispatch

A scheduler can organize pending tasks via:

- A **FIFO queue** to process arrivals first-come, first-served.
- A **priority queue / heap** to pick the highest-priority ready task.
- A **set or map** when frequently looking up tasks by ID.

For the exact same task set, representations yield different **next-task selection costs** and **scheduling policies**. Swapping a queue for a heap is not merely a storage tweak: if business logic mandates strict FIFO, priority ordering **changes semantics**.

In memory, contiguous arrays have very different cache locality than heap-allocated linked nodes. Real benchmarking must account for **cache locality**, allocation, and access patterns, not just Big-O.

### 15.3. Networking: Representations for Transmission and Parsing

Messages can be encoded as JSON text, binary frames, or dictionary-encoded formats, differing in:

- Payload size on the wire.
- Serialization/deserialization CPU cost.
- Readability and debuggability.
- Version compatibility.
- Missing fields, field ordering, and type fidelity.

Compact encodings save bandwidth yet spend CPU; lossy encodings can prevent receivers from reconstructing records faithfully. Therefore enforce **protocol contracts**, compatibility tests, and round-trip verification.

For example, compressing book codes into ranks `0..k-1` shrinks payloads only when **both sides share the exact same lookup table**. Version mismatch or stale indices make compact numbers resolve to **the wrong book**.

### 15.4. Multi-Component Systems and Consistency

A service may keep an in-memory index for fast reads while the database remains the source of truth. When source data changes, the index must be:

- Updated synchronously under an appropriate consistency mechanism; or
- Refreshed on a documented schedule with acceptable staleness bounds.

Otherwise answers are fast yet **stale**. For strict invariants like non-negative inventory or approving only one borrow request when one copy remains, never rely purely on an unsynchronized cache to authorize writes. Verify invariants at the authoritative store with proper concurrency control.

## 16. Proving Transformations Correct via Invariants

Every transformation should state **what is preserved** and how to verify it.

| Transformation | Invariant or Preserved Relation |
| --- | --- |
| List → unique-key map | Every key in the list maps to its exact unique record. |
| Sorting `(value, index)` pairs | Every original element appears once paired with its exact original index. |
| Prefix sums | \(P_0=0\) and \(P_{i+1}-P_i=a_i\). |
| Difference array | Cumulative sum of difference array equals values after all updates. |
| Coordinate compression | \(x<y\iff rank(x)<rank(y)\) across compressed values. |
| Closed integer interval to half-open | \(\{l,\ldots,r\}=\{i\mid l\le i<r+1\}\) within valid discrete bounds. |
| Prerequisite rules → graph | Each constraint “u before v” maps to edge \(u\to v\). |

### 16.1. Inductive Proof Example for Prefix Sums

**Claim:** after constructing \(P\):

\[
P_k=\sum_{i=0}^{k-1}a_i
\]

for every \(k\) from 0 to \(n\).

- **Base \(k=0\):** the empty sum is 0, matching \(P_0\).
- **Hypothesis:** \(P_k\) equals the sum of the first \(k\) elements.
- **Step:** \(P_{k+1}=P_k+a_k\) equals the sum of the first \(k+1\) elements.

Thus prefix sums are exact. Taking \(P_r-P_l\) cancels elements before \(l\), proving the range-sum formula.

### 16.2. Systematic Testing

When implementing a transformation, check:

1. **Empty boundaries:** empty list, empty range, empty graph.
2. **Duplicates:** duplicate IDs, equal values, parallel edges.
3. **Special values:** negative numbers, 0, leading-zero codes, boundary timestamps.
4. **Large scale:** big arrays, huge coordinates, many queries.
5. **Inverse mapping or property checks:** verify decoded values match original records.
6. **Equivalence with a simple slow reference:** on small inputs, cross-check against a direct scan or brute force.
7. **Updates:** after source data mutates, is the auxiliary representation still valid?

Example testing prefix sums over all slices:

```python
a = [3, -2, 5, 1]
p = tao_tong_tien_to(a)

for l in range(len(a) + 1):
    for r in range(l, len(a) + 1):
        assert tong_doan(p, l, r) == sum(a[l:r])
```

This is a finite check on one small array, not a proof for all inputs. Invariants establish confidence across the **entire valid domain**; tests catch implementation and edge-case bugs.

## 17. Common Pitfalls

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Converting list to set and forgetting multiplicities. | Wrong counts or ordering. | Specify preserved queries; use frequency maps when counting. |
| Building a dict without checking duplicate keys. | Silent overwrites, lost records. | Enforce uniqueness or store lists per key. |
| Running binary search on unsorted data. | Discards the half containing the target. | State and check sortedness preconditions. |
| Sorting and forgetting original indices. | Cannot return original positions per spec. | Store `(value, index)` pairs or reverse map. |
| Using prefix sums on mutating data without updates. | Returns stale sums. | Define update rules or choose a dynamic structure. |
| Treating rank differences as real distances after compression. | Loses true magnitudes. | Keep original value table; use ranks only for ordering. |
| Mixing closed `[l,r]` and half-open `[l,r)`. | Off-by-one boundary bugs. | Standardize interval contracts early. |
| Modeling edges in the wrong direction. | Graph algorithms return invalid orders or paths. | Verify edge meaning on small examples. |
| Normalizing IDs by stripping leading zeros or accents. | Distinct IDs collide into one. | Separate exact IDs from fuzzy search keys. |
| Measuring only query time, ignoring build cost. | Poor choice for one-off queries. | Include setup, updates, memory, and maintenance. |
| Cached index drifts out of sync with source of truth. | Business decisions act on stale state. | Define synchronization and authoritative checks. |
| Believing changing representation always speeds up everything. | Bloats memory or slows down other operations. | Measure on realistic workloads and state trade-offs. |

## 18. Practice Exercises with Guided Solutions

### Exercise 1 — Membership vs. Occurrence Count

Given book codes:

```text
["001", "003", "001", "007", "003", "003"]
```

Choose representations for:

1. “Does code `003` appear?”
2. “How many times does code `003` appear?”
3. “What is the index of the second occurrence of `003`?”

**Hint:** Question 1 needs only a set; Question 2 suits a frequency map `code → count`; Question 3 must keep **positions**, e.g., `code → list of indices` or raw sequence. Three questions demand **three levels of retained information**.

### Exercise 2 — Multiple Range-Sum Queries

Given \(a=[2,4,-1,7,3]\):

1. Write the prefix sum array \(P\).
2. Compute the sum of `[1,4)` by subtracting two prefix values.
3. State what happens if element at index 2 increases by 10.

**Answer:**

\[
P=[0,2,6,5,12,15].
\]

\[
\operatorname{sum}(1,4)=P_4-P_1=12-2=10
\]

since \(4+(-1)+7=10\). Increasing \(a_2\) by 10 requires adding 10 to `P[3]`, `P[4]`, and `P[5]`; the old prefix array can no longer be used as-is.

### Exercise 3 — Coordinate Compression for the Right Purpose

Given coordinates `[100, 1000, 100, -20]`:

1. Compute compressed ranks.
2. Can rank difference measure the distance from 100 to 1000?
3. What information must be kept to recover original coordinates?

**Answer:** sorted distinct values are `[-20,100,1000]`, giving ranks `[1,2,1,0]`. You cannot use `2-1=1` as the original distance 900. Keep the lookup array mapping each rank back to its value.

### Exercise 4 — Scheduling Problem

Two meeting rooms have bookings:

```text
A: [08:00, 09:00)
B: [09:00, 10:00)
C: [08:30, 09:30)
```

Under half-open intervals, which pairs overlap?

**Answer:** A and B **do not overlap**; A and C overlap on `[08:30,09:00)`; B and C overlap on `[09:00,09:30)`. If cleanup buffer time is required between meetings, model that **additional business rule** explicitly.

### Exercise 5 — Cyclic Dependency Rules

Given tasks:

```text
Design → Code
Code → Test
Test → Design
```

Represent as a directed graph and explain why no valid execution order exists.

**Hint:** the graph forms a cycle. Every task requires another task in the cycle to finish first, leaving no in-degree-0 vertex to start. Topological sort fails **correctly due to contradictory constraints**, not because the algorithm is weak.

### Exercise 6 — Choosing Between Index and Scan

Suppose:

- There are 100,000 records.
- Only **one** lookup runs before the program exits.
- Building a new hash index requires reading all 100,000 records.

Is building a hash table necessary?

**Hint:** no. One linear scan suffices and avoids index memory. When the same dataset serves many lookups, indexing pays off. Weigh query frequency, update rate, memory, and environment.

### Exercise 7 — Proving a Transformation

Prove that after sorting `(value, original_index)` pairs, every original index appears **exactly once** in the result, assuming one pair is built per list element.

**Hint:** pairing is one-to-one by index; sorting only permutes pairs without adding or dropping elements. Thus the set of original indices is preserved. That property breaks if you **convert the list to a set of values** before sorting.

### Exercise 8 — Verifying a New Representation Against a Reference

Write a script generating many small integer arrays and valid ranges `[l,r)`, checking:

```python
sum(a[l:r]) == tong_doan(tao_tong_tien_to(a), l, r)
```

Explain the test's limitation: it verifies only generated cases, not all possible inputs. Pair it with the prefix-sum inductive proof across the valid domain for general confidence.

## 19. Self-Check Table When Choosing a Representation

| Question | Sign of Clear Design |
| --- | --- |
| What exact question must be answered? | Inputs, outputs, and correctness criteria are stated. |
| Which step does the original representation make costly? | Repeated scans or hidden structure identified. |
| Which operation does the new representation speed up? | Specific algorithm exploiting new structure identified. |
| What must be preserved? | Invariant or inverse mapping specified when needed. |
| Are there duplicates, empties, or anomalies? | Policies defined and boundaries tested. |
| Is order, position, or magnitude lost? | Impact on original output evaluated. |
| What are build / query / update costs? | Total operations and memory accounted for. |
| Can data mutate concurrently? | Synchronization or acceptable staleness policy defined. |
| Are there type, normalization, or precision issues? | No lost IDs or arithmetic violations. |
| Can it be verified against a reference? | Tests, invariants, and counterexamples in place. |

## 20. Summary

**Changing representation** is an algorithm design technique that exposes and exploits hidden structure:

- **Hash maps** turn repeated key lookups into direct access, trading off index build and maintenance costs.
- **Sorting** reveals order for binary search, two pointers, and grouping; retain original indices when required.
- **Prefix sums** turn range sums into subtraction; **difference arrays** turn batch range updates into boundary edits.
- **Coordinate compression** preserves order and equality, not distances or magnitudes.
- **Half-open intervals** standardize boundaries; **graphs** turn dependencies into paths, topological orders, and cycle checks; **bitmasks** compact small binary attribute sets.

Sound design does not stop at “runs faster.” It **preserves required problem semantics**, accounts for setup and update costs, and verifies via invariants, edge cases, and realistic measurements.

Whenever facing a tough problem, ask three questions: **“How is the data currently represented?”**, **“What re-representation would make the key operation simple?”**, and **“What must remain preserved so the answer stays right?”** Those bridge mathematical thinking, data structures, algorithms, and dependable software engineering.
