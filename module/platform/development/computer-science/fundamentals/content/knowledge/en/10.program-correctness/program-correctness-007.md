# Boundary Conditions, Indexing, and Off-by-One Errors

A search program traverses a 5-element list using indices 0 through 5 instead of 0 through 4. It is off by **just one unit**, yet the last access can raise an error, read out-of-bounds memory, or produce an incorrect result. Conversely, if it stops too early, the program can **miss** the last element. Such seemingly small slips are collectively called **off-by-one errors** (OBOE).

In the **Program Correctness** chapter of computer science fundamentals, understanding boundary conditions is essential for turning specifications into reliable code: from loops, arrays, strings, and binary search to sliding windows, data pagination, buffers, and time intervals. The issue is not merely remembering `<` instead of `<=`; what matters is **precisely defining index domains, interval conventions, and algorithm invariants**.

## Learning Objectives

After this lesson, you can:

1. Determine the valid index domain for a data structure of `n` elements and distinguish **element positions** from **boundaries between elements**.
2. Use **closed**, **open**, and **half-open** intervals consistently; convert between 0-based and 1-based indexing conventions.
3. Detect and fix off-by-one errors in loops, slices, binary search, 2D arrays, and pagination.
4. Explain why empty inputs, single elements, first/last elements, and exact threshold values are essential test cases.
5. State loop invariants, termination conditions, and brief proofs to guarantee a program neither omits elements nor reads out of range.
6. Connect index boundaries to buffer sizes, time intervals, database queries, and resource bugs in real systems.

## 1. What Are Boundary Conditions, and Why Is “Off by One” Serious?

**Boundary conditions** describe algorithm behavior at values near limits of the input or state domain. Examples:

- A list with `0`, `1`, or `n` elements.
- An index equal to `0`, `n-1`, or `n`.
- A value equal to threshold `50` instead of `49` or `51`.
- A segment of length `0`, `1`, or ending right at the data boundary.
- A first data page, a partially filled last page, or an out-of-range page.

**Off-by-one errors** happen when iteration counts, start/end indices, lengths, or comparison conditions differ by **exactly one step or one element** from requirements. Common forms:

| Intent | Possible mistake | Consequence |
| --- | --- | --- |
| Traverse `n` elements at `0..n-1` | Loop up to `i <= n` | One extra step, may read `A[n]` |
| Include last element | Stop at `i < n-1` | Misses `A[n-1]` |
| Take `k` elements from `start` | End at `start+k-1` with exclusive-end slice | Takes only `k-1` elements |
| Allow value equal to threshold | Use `>` instead of `>=` | Wrong right at threshold value |
| Return first position in list | Mix 1-based ordinal with 0-based index | Displays or accesses wrong position |

Depending on language and environment, invalid access can trigger **controlled exceptions**, **undefined behavior**, **data corruption**, or subtle bugs that still yield plausible results. Thus we must verify both **index validity** and **result correctness**.

## 2. Elements and Boundaries: The Most Important Idea

Consider a four-element list:

```text
Elements:      A       B       C       D
Indices:       0       1       2       3
Boundaries: 0      1       2       3       4
```

The list has **4 elements** yet **5 boundary positions**, from 0 to 4. Boundary 4 lies **after the last element**, not as a valid element index.

With `n` elements under 0-based indexing:

- **Valid element indices:** `0 ≤ i < n`.
- **Last element index:** `n - 1`, **only when `n > 0`**.
- **Valid segment boundaries:** `0 ≤ b ≤ n`.
- **End boundary:** `n`; used as an **exclusive** end point yet **must not be accessed as `A[n]`**.

This is why half-open interval `[0,n)` is so natural: it contains exact indices `0,1,\ldots,n-1`, while `n` represents the boundary right after the last element.

### Special Case of `n = 0`

When the list is empty:

```text
n = 0
Valid element indices: none.
Valid boundaries: only 0.
Index interval: [0,0), an empty interval.
```

Hence we cannot access `A[0]`, nor use `A[n-1]` for the “last element” without first checking `n > 0`. In Python, `A[-1]` also raises `IndexError` when `A` is empty.

## 3. Closed, Open, and Half-Open Intervals

Mathematical notation states precisely whether endpoints are included or excluded.

| Notation | Condition on `i` | Integers for `l=2, r=5` | Element count |
| --- | --- | --- | --- |
| `[l,r]` | `l ≤ i ≤ r` | `2,3,4,5` | `r-l+1` if `l ≤ r` |
| `[l,r)` | `l ≤ i < r` | `2,3,4` | `r-l` if `l ≤ r` |
| `(l,r]` | `l < i ≤ r` | `3,4,5` | `r-l` if `l ≤ r` |
| `(l,r)` | `l < i < r` | `3,4` | `max(0,r-l-1)` over integers |

The formulas above apply when endpoints and elements are counted in **integer units**, assuming corresponding order. For real intervals, “length” is not element count — a segment can hold infinitely many real numbers.

### 3.1. Why `[l,r)` Is Often Convenient in Programming

For a half-open interval with `0 ≤ l ≤ r ≤ n`:

1. **Element count equals `r-l`** — no need to add 1.
2. **Empty interval** is written `[l,l)`, needing no special sentinel boundary.
3. **Adjacent intervals do not overlap:** `[a,b)` and `[b,c)`.
4. **Entire array** is `[0,n)`, using exact end boundary `n`.
5. Interval `[l,r)` can be split at `m` into `[l,m)` and `[m,r)`.

```text
Original:   [0, 8)
Left part:  [0, 3)    -> indices 0,1,2
Right part: [3, 8)    -> indices 3,4,5,6,7

Lengths: 3 + 5 = 8.
No element missed and none double-counted at boundary 3.
```

### 3.2. Converting from Closed to Half-Open

If asked to “take indices from `l` **through** `r`”, the closed interval is `[l,r]`. To slice under half-open conventions, convert to `[l,r+1)`, provided boundaries stay within valid bounds.

Conversely, a non-empty interval `[l,r)` has indices `l` through `r-1`. **Do not take `r-1` when the interval is empty** and treat it as a last element.

### 3.3. Do Not Convert Mechanically Across Every Domain

On bounded integers, writing `r+1` also requires checking **overflow** if `r` is near the maximum representable value. On **time**, there is no universal “smallest unit” across systems to add to an end timestamp. Thus half-open intervals excel by expressing boundaries directly without guessing “add 1” in some unit.

## 4. Loops with Exact Ranges: From `range` to C Boundaries

### 4.1. Traversing Every Element in Python

```python
def tong_danh_sach(a: list[int]) -> int:
    tong = 0
    for i in range(len(a)):
        tong += a[i]
    return tong


print(tong_danh_sach([]))          # 0
print(tong_danh_sach([7]))         # 7
print(tong_danh_sach([2, 5, 8]))   # 15
```

With `n = len(a)`, `range(n)` generates indices `0` through `n-1`. When `n=0`, the loop runs **0 times**, so `a[0]` is never accessed.

These two snippets differ:

```python
n = 4
print(list(range(n)))       # [0, 1, 2, 3]
print(list(range(n + 1)))   # [0, 1, 2, 3, 4]
```

The second runs **5 times**, not 4 times. `range(start, stop)` in Python uses an **exclusive stop** for positive step; with arbitrary step, the stop-exclusion rule is preserved along the traversal direction.

### 4.2. The `<=` Bug with 0-Based Indexing

**Wrong** pseudocode example:

```text
i ← 0
WHILE i ≤ n DO
    PROCESS A[i]
    i ← i + 1
END WHILE
```

For `n` elements, this loop tries to access `A[n]` on the last step. Right version:

```text
i ← 0
WHILE i < n DO
    PROCESS A[i]
    i ← i + 1
END WHILE
```

`<=` is not always wrong. If a requirement **counts from 1 to `n`, inclusive of `n`**, then `i ≤ n` can be right — yet then `i` represents a **counting value**, not a 0-based array index. Bugs happen when **mixing two conventions**.

### 4.3. Traversing Backward from End to Start

```python
def dao_nguoc_bang_chi_so(a: list[int]) -> list[int]:
    ket_qua = []
    for i in range(len(a) - 1, -1, -1):
        ket_qua.append(a[i])
    return ket_qua


print(dao_nguoc_bang_chi_so([4, 9, 2]))  # [2, 9, 4]
print(dao_nguoc_bang_chi_so([]))         # []
```

In `range(n-1,-1,-1)`:

- Starts at `n-1`.
- Step `-1` decrements the index.
- Stop `-1` **is excluded from the sequence**; thus the last visited index is `0`.
- For `n=0`, the call becomes `range(-1,-1,-1)`, an empty sequence.

In contrast, `range(n-1,0,-1)` skips **index 0**. This is a common off-by-one error in reverse traversal.

### 4.4. Difference Between Index and Ordinal Number

A UI may number items **1, 2, 3**, while Python lists index **0, 1, 2**. If a user picks the `k`-th item (1-based), the array index is `k-1`, provided `1 ≤ k ≤ n`.

Example:

```python
def muc_theo_so_thu_tu(a: list[str], k: int) -> str:
    if type(k) is not int or not 1 <= k <= len(a):
        raise ValueError("Ordinal must be from 1 to element count")
    return a[k - 1]


print(muc_theo_so_thu_tu(["A", "B", "C"], 1))  # A
print(muc_theo_so_thu_tu(["A", "B", "C"], 3))  # C
```

Outputs should state clearly whether they are **indices** or **ordinals**. Returning index `0` and displaying it directly as “item 0” may conflict with UI conventions.

## 5. Proving Loops Are Not Off-by-One Using Invariants

An effective way beyond “test-run looks right” is identifying a **loop invariant** and a **progress quantity**.

Consider summation:

```text
n ← length(A)
i ← 0
tong ← 0

WHILE i < n DO
    tong ← tong + A[i]
    i ← i + 1
END WHILE

RETURN tong
```

We state the invariant at the **start of each condition check**:

> `0 ≤ i ≤ n`, and `tong` equals the sum of elements with indices in `[0,i)`.

### 5.1. Initialization

When `i=0`, segment `[0,0)` is empty and the sum of an empty segment is 0 by convention. Thus `tong=0` holds; `0 ≤ i ≤ n` also holds when `n ≥ 0`.

### 5.2. Maintenance

If `i < n`, index `i` is valid. The algorithm adds `A[i]` to the sum, then increments `i` by one. The new result is the sum of `[0,i+1)`; thus the invariant continues to hold.

### 5.3. Termination

When `i < n` is false, we have `i ≥ n`. Combined with `i ≤ n` from the invariant, `i=n`. Therefore `tong` is the sum of `[0,n)`, i.e., **the whole list, nothing missed and nothing extra**.

### 5.4. Why Does It Halt?

On each executed iteration, `n-i` is a non-negative integer and decreases by 1. Since `n` is finite and constant, the loop cannot continue forever.

This argument proves both **partial correctness** upon loop termination and **termination** under the stated assumptions. It is a boundary-checking method far stronger than inspecting `i` in a few examples.

## 6. Linear Search: First Position, Last Position, and Not-Found Cases

**Requirement:** given list `A` and value `x`, return the smallest index `i` such that `A[i] = x`; if absent, return `-1`.

```python
def tim_dau_tien(a: list[int], x: int) -> int:
    for i in range(len(a)):
        if a[i] == x:
            return i
    return -1


print(tim_dau_tien([], 7))          # -1
print(tim_dau_tien([7], 7))         # 0
print(tim_dau_tien([4, 9, 2, 9], 9))  # 1
print(tim_dau_tien([4, 9, 2, 9], 8))  # -1
```

Replacing `range(len(a))` with `range(len(a)-1)` **misses the last element**. The bug may stay hidden in examples where the target lies near the front; deliberately test cases matching only at the **last position**.

### Test Cases Clearly Distinguishing Bugs

| List | Target | Right result | Bug it can expose |
| --- | ---: | ---: | --- |
| `[]` | 5 | -1 | Accessing element when list is empty |
| `[5]` | 5 | 0 | Missing single-element list |
| `[1,2,5]` | 5 | 2 | Failing to check last element |
| `[5,1,2]` | 5 | 0 | Skipping first element |
| `[1,5,5]` | 5 | 1 | Returning last match instead of first |
| `[1,2,3]` | 5 | -1 | Accessing `A[n]` after full scan |

Do not conflate “not found” with “invalid input”: if the list or comparison has its own contract, validate and report errors explicitly before returning positions.

## 7. Binary Search: Open/Closed Boundaries Determine the Algorithm

Binary search is especially prone to off-by-one bugs because each iteration must discard the right part of the **candidate interval**. First, assume `A` is **sorted non-decreasingly**.

We build **`lower_bound`**: find the first index whose element is **greater than or equal to** `x`. If no such element exists, return `n` — the **boundary after the last element**, not a valid access index.

### 7.1. Half-Open Interval Convention `[lo,hi)`

Initialize:

```text
lo = 0
hi = n

Candidates under consideration: [lo, hi)
```

Each time choose `mid = (lo + hi) // 2` in Python context (integers do not overflow fixed widths).

- If `A[mid] < x`, all indices `≤ mid` have values **smaller than `x`** since the array is sorted. Discard them with `lo = mid + 1`.
- If `A[mid] ≥ x`, `mid` could be the first qualifying position. Keep `mid` inside candidates with `hi = mid`.

**Do not** use `hi = mid - 1` in this version, because `hi` is an **exclusive boundary** and `mid` could still be the answer.

### 7.2. Implementation

```python
def lower_bound(a: list[int], x: int) -> int:
    """First index with a[i] >= x; returns len(a) if absent."""
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


def tim_nhi_phan_dau_tien(a: list[int], x: int) -> int:
    i = lower_bound(a, x)
    return i if i < len(a) and a[i] == x else -1


print(lower_bound([], 3))                   # 0
print(lower_bound([1, 3, 3, 7], 3))         # 1
print(lower_bound([1, 3, 3, 7], 5))         # 3
print(lower_bound([1, 3, 3, 7], 8))         # 4
print(tim_nhi_phan_dau_tien([1, 3, 3, 7], 3))  # 1
print(tim_nhi_phan_dau_tien([1, 3, 3, 7], 8))  # -1
```

For an empty array, `lo=hi=0`, the loop skips and `lower_bound` returns valid boundary `0`. The exact-match function checks `i < len(a)` **before reading `a[i]`**, avoiding out-of-bounds reads when `i=n`.

### 7.3. Trace Table with Duplicate Elements

Given `A = [1,3,3,7]` and `x=3`:

| Step | `lo` | `hi` | `mid` | `A[mid]` | Condition `A[mid] < 3` | Update |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | 0 | 4 | 2 | 3 | False | `hi = 2` |
| 2 | 0 | 2 | 1 | 3 | False | `hi = 1` |
| 3 | 0 | 1 | 0 | 1 | True | `lo = 1` |
| Exit | 1 | 1 | — | — | `lo < hi` false | Return `1` |

Two elements equal 3 at indices 1 and 2, yet `lower_bound` returns **1**. A binary search returning immediately on equality might return **2**, failing the *first position* specification.

### 7.4. Invariant and Termination Condition

Throughout the loop, we maintain:

- `0 ≤ lo ≤ hi ≤ n`.
- Every index `i < lo` has `A[i] < x`.
- Every index `i ≥ hi` with `i < n` has `A[i] ≥ x`.

When `lo=hi`, position `lo` is the exact first boundary between elements smaller than `x` and elements greater than or equal to `x`. Whenever `lo<hi`, each iteration shrinks `hi-lo`: if `A[mid]<x` then `lo` increases, else `hi` decreases since `mid<hi`. Thus the algorithm terminates.

Iteration count grows as `O(log(n+1))`; auxiliary space is `O(1)` assuming constant-cost comparisons and element accesses. The **sorted array** condition is essential; dropping it breaks the invariant that elements before/after boundaries obey ordering.

### 7.5. Another Convention: Closed Interval `[lo,hi]`

Binary search can be written with `lo=0`, `hi=n-1`, loop condition `lo <= hi`, updating `hi = mid - 1` or `lo = mid + 1` per branch. That is the **closed convention** and can also be right.

Key point: **never mix** pieces of the two conventions. Using `hi=n` (half-open) with `lo <= hi` (closed) risks accessing `A[n]`; using `hi=mid-1` inside a half-open `lower_bound` can skip the true answer position.

In languages with fixed-width integers, `lo + (hi-lo)//2` is often preferred over `(lo+hi)//2` to prevent overflow when adding two large bounds; still verify type ranges and subtraction behavior in your language.

## 8. Slicing, Segment Lengths, and Prefix Sum Arrays

### 8.1. Taking Exactly `k` Elements

Python slice `a[l:r]` selects elements in `[l,r)`. To take exactly `k` elements starting from `start`:

```python
def cat_dung_k(a: list[int], start: int, k: int) -> list[int]:
    if type(start) is not int or type(k) is not int:
        raise TypeError("start and k must be integers")
    if not (0 <= start <= len(a) and 0 <= k <= len(a) - start):
        raise ValueError("Requested slice is out of list bounds")
    return a[start : start + k]


a = [10, 20, 30, 40, 50]
print(cat_dung_k(a, 1, 3))  # [20, 30, 40]
print(cat_dung_k(a, 5, 0))  # []
```

The function checks boundaries explicitly because Python slicing by default **raises no error if bounds exceed list length**; it silently returns fewer elements than intended. E.g., `a[3:999]` does not throw just because `999` exceeds `len(a)`. In an API requiring “exactly 3 elements”, silent clamping can hide caller bugs.

For `[start,start+k)`, length equals `k`. Using `a[start:start+k-1]` takes `k-1` elements in normal cases.

### 8.2. Prefix Sum

Given integer array `a` of `n` elements, define `prefix` of length `n+1`:

$$
prefix[0]=0,\qquad prefix[i+1]=prefix[i]+a[i]
\quad(0\le i<n).
$$

Then the sum of elements in the **half-open** interval `[l,r)` is:

$$
\operatorname{sum}(a[l:r])=prefix[r]-prefix[l].
$$

```python
def tao_prefix(a: list[int]) -> list[int]:
    prefix = [0]
    for x in a:
        prefix.append(prefix[-1] + x)
    return prefix


def tong_doan(prefix: list[int], l: int, r: int) -> int:
    n = len(prefix) - 1
    if type(l) is not int or type(r) is not int:
        raise TypeError("Both bounds must be integers")
    if not 0 <= l <= r <= n:
        raise ValueError("Require 0 <= l <= r <= n")
    return prefix[r] - prefix[l]


a = [2, 5, 8, 1]
p = tao_prefix(a)          # [0, 2, 7, 15, 16]
print(tong_doan(p, 1, 3)) # 5 + 8 = 13
print(tong_doan(p, 2, 2)) # 0 (empty segment)
print(tong_doan(p, 0, 4)) # 16 (entire array)
```

**Why `n+1` cells?** `prefix[i]` represents the sum of the **first `i` elements**, so beyond `n` element ends it needs a value at boundary 0. Index `prefix[n]` is valid even though `a[n]` is invalid. This clearly shows **index limits depend on the structure being accessed**, not just on original `n`.

### 8.3. Window Length and Update Mistakes

For a half-open window `[l,r)`, the number of elements inside the window is `r-l`. If a window of **exact length `k`** is needed, the condition is `r-l=k`.

When sliding from `[l,r)` to `[l+1,r+1)`, we **remove `a[l]`** and **add `a[r]`**. At the final window ending at `n`, we must not try to add `a[n]`.

```python
def tong_tung_cua_so(a: list[int], k: int) -> list[int]:
    if type(k) is not int or not 1 <= k <= len(a):
        raise ValueError("k must be from 1 to list length")

    tong = sum(a[:k])
    ket_qua = [tong]
    for r in range(k, len(a)):
        tong += a[r] - a[r - k]
        ket_qua.append(tong)
    return ket_qua


print(tong_tung_cua_so([2, 5, 8, 1], 2))  # [7, 13, 9]
```

With `n` elements and `1 ≤ k ≤ n`, the count of length-`k` windows is **`n-k+1`**. Case `k=n` has **one** window; `k=1` has `n` windows. Formula `n-k` misses the last window.

## 9. Two-Dimensional Arrays: Rows and Columns Have Separate Bounds

A 0-indexed grid with `R` rows and `C` columns has coordinate domain:

$$
0\le r<R,\qquad 0\le c<C.
$$

For matrix:

```text
      c=0  c=1  c=2
r=0    1    2    3
r=1    4    5    6
```

We have `R=2`, `C=3`. The last cell is `(1,2)`; row `2` and column `3` do not exist. Mixing up `R` and `C` can go undetected if testing only **square matrices**, so always test both **2×3** and **3×2** cases.

### 9.1. Traversing All Cells

```python
def tong_ma_tran(grid: list[list[int]]) -> int:
    if not grid:
        return 0
    cols = len(grid[0])
    if any(len(row) != cols for row in grid):
        raise ValueError("Matrix must have equal column counts")

    tong = 0
    for r in range(len(grid)):
        for c in range(cols):
            tong += grid[r][c]
    return tong


print(tong_ma_tran([[1, 2, 3], [4, 5, 6]]))  # 21
print(tong_ma_tran([]))                      # 0
```

Case `grid=[]` has no rows. Case `grid=[[],[]]` has two rows yet **zero columns**, so the inner loops access no cells either. Checking rectangular shape prevents errors when one row is shorter than others.

### 9.2. Checking Neighboring Cells

When traversing a grid or cell graph, check both coordinates:

```python
def lang_gieng_bon_huong(
    r: int, c: int, rows: int, cols: int
) -> list[tuple[int, int]]:
    if not (0 <= r < rows and 0 <= c < cols):
        raise ValueError("Origin cell must lie in a non-empty grid")

    ket_qua = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols:
            ket_qua.append((nr, nc))
    return ket_qua


print(lang_gieng_bon_huong(0, 0, 2, 3))  # [(1, 0), (0, 1)]
```

At the top-left corner, both **up** and **left** directions go out of bounds, leaving only two neighbors. Replacing `nr < rows` with `nr <= rows` can generate nonexistent row coordinate `rows`.

## 10. Indices, Bytes, and Characters: Boundaries Do Not Always Coincide

For Unicode text, distinguish:

- **Byte:** storage or transmission unit.
- **Unicode code point:** abstract code point, e.g., character `A` is U+0041.
- **Grapheme cluster:** user-perceived character unit, potentially spanning multiple code points.

Python example:

```python
chu = "é"     # U+00E9, one code point
print(len(chu))                  # 1
print(len(chu.encode("utf-8")))  # 2 bytes

to_hop = "e\u0301"  # letter e plus combining acute accent
print(len(to_hop))               # 2 code points
print(len(to_hop.encode("utf-8")))  # 3 bytes
```

Two strings can render nearly identically while differing in **code point** length and **byte** length. Python `len(str)` counts string code points, not UTF-8 bytes or displayed grapheme clusters. Thus “truncate to 10 user-visible characters” needs different segmentation rules from “take 10 bytes” or “take 10 code points”.

An off-by-one bug at a byte boundary can slice **mid-UTF-8 byte sequence** of a character, making decoders unable to parse valid text. In languages or APIs using **UTF-16 code units**, boundaries differ again; verify exact units indexed by the API.

### Negative Indices in Python Are a Language-Specific Rule

Python permits `a[-1]` for the last element **when the list is non-empty**. Do not infer from this that `-1` is a universally valid index across all languages, or that an indexing formula outside `[0,n)` is safe. If an algorithm specification assumes non-negative indices, adhere to that convention in proofs.

## 11. Data Pagination: Page Numbers and Offsets Use Different Conventions

Many APIs or UIs number pages **from 1**, whereas data filters and SQL `OFFSET` count skipped records **from 0**.

If:

- `page` is the 1-based page number;
- `size` is maximum items per page, with `size>0`;
- `n` is total items;

then:

$$
offset=(page-1)\cdot size.
$$

In a 0-indexed array, page `page` corresponds to interval:

$$
[\,offset,\ \min(offset+size,n)\,).
$$

When `offset\ge n`, the page has no elements. Under a common convention, total pages for `n>0` is:

$$
pages=\left\lceil\frac{n}{size}\right\rceil
=\left\lfloor\frac{n+size-1}{size}\right\rfloor.
$$

When `n=0`, one may define `pages=0`; some UIs still show “empty page 1”, yet that is a **presentation rule**, not a data page containing items.

### 11.1. Example: 23 Elements, 10 Elements Per Page

| User page | `offset` | Index interval | Element count |
| ---: | ---: | --- | ---: |
| 1 | 0 | `[0,10)` | 10 |
| 2 | 10 | `[10,20)` | 10 |
| 3 | 20 | `[20,23)` | 3 |
| 4 | 30 | Empty because starting after data | 0 |

Total data pages is **3**. Computing `offset = page*size` starts “page 1” at index 10 and **drops the first 10 records**.

### 11.2. Python Implementation

```python
def lay_trang(a: list[int], page: int, size: int) -> list[int]:
    if type(page) is not int or page < 1:
        raise ValueError("page must be an integer >= 1")
    if type(size) is not int or size <= 0:
        raise ValueError("size must be a positive integer")

    start = (page - 1) * size
    end = min(start + size, len(a))
    return a[start:end]


a = list(range(23))
print(lay_trang(a, 1, 10))  # [0, 1, ..., 9]
print(lay_trang(a, 3, 10))  # [20, 21, 22]
print(lay_trang(a, 4, 10))  # []
```

In SQL, analogous logic can be:

```sql
SELECT id, title
FROM lessons
ORDER BY id
LIMIT 10 OFFSET 20;
```

The illustrative query fetches up to 10 records after skipping the first 20 ordered by `id`. **`ORDER BY` is required** for stable deterministic page ordering; in real applications, choose a sufficiently unique sort key to avoid nondeterministic ordering on ties.

**Practical boundary:** when records are inserted/deleted between page fetches, `OFFSET` pagination can still produce duplicate or skipped records as the result set shifts. This is no longer merely a `+1/-1` formula bug, but a problem of **data snapshots, consistency, and pagination strategy choice** (such as keyset/cursor pagination when appropriate).

## 12. Time Intervals: Prefer Half-Open Boundaries

Suppose we count API requests occurring on a day in a **specified time zone**. Using the interval:

```text
[2026-11-29 00:00, 2026-11-30 00:00)
```

an event right at the **start of the 29th** is counted; an event right at the **start of the 30th** is not. The next day's interval begins right at that boundary, preventing double counting.

Illustrative query:

```sql
SELECT COUNT(*)
FROM request_log
WHERE observed_at >= :from_time
  AND observed_at < :to_time;
```

Both parameters must share the same timestamp convention (e.g., UTC) and concrete values matching the domain. For local-day reports, convert **both local day-start boundaries** to corresponding UTC instants; not every day in every time zone is exactly 24 hours due to daylight saving transitions in some regions.

### Why Avoid Ending at “23:59:59”?

A system may store timestamps down to milliseconds, microseconds, or finer units. Using `<= 23:59:59` can **miss** events like `23:59:59.500`. Using `< 00:00` of the next day avoids guessing the system's **smallest time unit**.

### When Is a Closed Bound Needed?

If a business rule states “submissions **up to exact 17:00:00 remain valid**”, the condition can be `submitted_at <= deadline`. Using `< deadline` rejects submissions right on the deadline. **No single operator is universally right**: follow the exact meaning of “before”, “on or before”, “from”, and “through” in the specification.

## 13. Buffer Lengths, Storage Bounds, and Out-of-Range Risks

For a buffer holding `n` bytes, valid relative addresses to access **data bytes** are usually `[0,n)`. Writing or reading at offset `n` lies **outside the `n`-byte region**, unless the region was actually allocated larger and the contract permits access.

### 13.1. Null-Terminated Strings

In C, a **NUL-terminated** string with `n` content bytes needs one extra **`'\0'` byte** to mark the end. Thus the buffer must have at least `n+1` bytes:

```c
/* Conceptual example: "cat" has 3 ASCII content bytes
   plus 1 terminating byte. */
char word[4] = {'c', 'a', 't', '\0'};
```

Buffer `word` has size 4; indices `0,1,2,3` all lie inside the buffer. Index `3` is the terminator byte, **not a letter of the word**. Allocating only 3 bytes and still writing `'\0'` at `word[3]` writes out of bounds.

**Distinguish carefully:** content byte count, allocated cell count, and final boundary index are not always equal. System APIs may use different conventions for **capacity size**, **actual bytes read/written**, and **whether the terminator is included**; read each API contract carefully.

### 13.2. Off-by-One Errors Can Be Security Vulnerabilities

In languages permitting direct memory manipulation, out-of-bounds access can cause data corruption or information-security risks. Managed languages perform bounds checks and raise exceptions instead of reading/writing outside allowed regions. Both cases are **specification violations**, differing only in detection mechanism and consequences.

When computing allocation sizes, also check **integer overflow**: `n+1` or `count*element_size` may exceed finite numeric types. Checking `0 ≤ index < capacity` is safe only when `capacity` truly equals allocated capacity and index/size arithmetic obeys type rules.

## 14. Systematic Boundary-Condition Testing

Testing only a few “normal” inputs may miss off-by-one bugs. An effective method is **equivalence partitioning** followed by **selecting values right at boundaries**.

### 14.1. Sample Set for Value Domains

If the input condition is `0 ≤ x ≤ 100`, pick:

| Group | Illustrative value | Purpose |
| --- | --- | --- |
| Just below lower bound | `-1` | Must be rejected |
| Exact lower bound | `0` | Must be accepted |
| Just above lower bound | `1` | Valid value |
| Inside domain | `50` | Typical case |
| Just below upper bound | `99` | Valid value |
| Exact upper bound | `100` | Must be accepted |
| Just above upper bound | `101` | Must be rejected |

If the rule is instead **`x > 50`**, the triplet to test is `49,50,51`. Value `50` distinguishes `>` from `>=`.

### 14.2. Sample Set for Data Structures

For algorithms with arrays and indices:

- **Length `n`:** test 0, 1, 2, and a larger size.
- **Target position:** first element, last element, middle, absent.
- **Duplicates:** multiple equal elements; is **first** or **last** position required?
- **Segments:** `[0,0)`, `[0,1)`, `[0,n)`, `[n,n)`, `[n-1,n)` when `n>0`.
- **2D variants:** 1×1, 1×N, N×1, non-square N×M grids, and corner cells.
- **Pagination:** page 1, full last page, partial last page, page right after last.

### 14.3. Property-Based Testing Mindset

Beyond comparing concrete outputs, we can check **properties that must always hold**.

For `lower_bound` on a sorted array:

1. Result `i` must satisfy `0 ≤ i ≤ n`.
2. All elements before `i` must be smaller than `x`.
3. If `i < n`, element at `i` must be greater than or equal to `x`.

These properties suffice to characterize the **first boundary**; they mirror the algorithm's invariant. We can use test-data generators or small test loops, ensuring **generated inputs satisfy the sorted precondition**.

### 14.4. Python Testing Example with Standard Library

```python
from bisect import bisect_left


def kiem_tra_lower_bound():
    cac_mang = [
        [],
        [3],
        [1, 3, 3, 7],
        [2, 2, 2],
        [-5, -1, 0, 4],
    ]

    for a in cac_mang:
        for x in range(-6, 10):
            i = lower_bound(a, x)
            assert i == bisect_left(a, x)
            assert 0 <= i <= len(a)
            assert all(v < x for v in a[:i])
            assert all(v >= x for v in a[i:])


# After defining lower_bound, kiem_tra_lower_bound() can be called.
```

`bisect_left` is Python's standard function for finding the left insertion point in a sorted sequence, making it a useful **reference oracle in tests** for custom code. Still, matching outputs over a finite test set **does not replace** proving invariants and termination for all valid inputs.

### 14.5. Decision Tables and Automated Grading

Sometimes we must check a non-array boundary. Illustrative grading policy:

```text
If score >= 60: Pass.
Else: Fail.
```

A minimal test table should include `59`, `60`, `61`, plus invalid inputs if scores are bounded. Testing only `40` and `80` fails to distinguish `>=60` from `>60`.

## 15. Workflow for Finding and Fixing an Off-by-One Error

When suspecting an element-count, loop, or boundary error, follow this workflow:

1. **Rewrite the contract:** how many elements must the function process, are endpoints included/excluded, does it return an index or ordinal?
2. **Pick one interval convention:** `[l,r)` or `[l,r]`; explicitly record meanings of `l,r,n`.
3. **Write the invariant:** after each step, which elements are processed and which remain?
4. **Check initialization:** does the initial index sit right at the starting boundary?
5. **Check loop condition:** does it reach the end boundary accurately and stop before invalid access?
6. **Check update:** after each iteration, does state advance by exact step or needed window length?
7. **Trace three input types:** empty, single-element, and target-at-end inputs.
8. **Test both sides of thresholds:** `b-1,b,b+1` on integer domains; for time, test instants just before, exactly on, and after thresholds at system precision.
9. **Check postcondition:** is the return value in valid range, were all required elements visited, and do joined segments neither miss nor overlap?

### Boundary Inspection Flowchart

```mermaid
flowchart TD
    S["Suspect boundary error"] --> A["Define domain and interval convention"]
    A --> B["State initial values, condition, update"]
    B --> C{"Are all accesses in [0,n)?"}
    C -- "No" --> F["Fix indices or check order"]
    C -- "Yes" --> D{"Are all needed elements processed?"}
    D -- "No" --> F
    D -- "Yes" --> E["Trace empty, single, end-of-array, thresholds"]
    E --> G{"Postcondition and invariant hold?"}
    G -- "No" --> F
    F --> B
    G -- "Yes" --> H["Add tests and finish"]
```

Sometimes bugs arise from mismodeling requirements rather than operators. For example, a specification says “last 10 records” yet code uses start/end dates in the wrong time zone; then fix the **data boundary definition**, not merely `<` to `<=`.

## 16. Common Misconceptions

| Misconception | Why wrong | Right understanding |
| --- | --- | --- |
| “An `n`-element array has `A[n]` as last element” | 0-based indices only go up to `n-1` | `n` is the post-end boundary |
| “Always use `<=` to avoid missing the last element” | May cause extra iteration with `i=n` | Set condition per index convention |
| “Interval `[l,r)` has `r-l+1` elements” | Right endpoint `r` is excluded | Length is `r-l` |
| “An empty segment is always an error” | `[l,l)` is valid in many algorithms | Distinguish empty interval from invalid access |
| “Out-of-bounds Python slices always raise errors” | Slices usually clamp to valid range | Validate explicitly if exact count is required |
| “Binary search hitting equality guarantees first position” | May land on a middle duplicate | Use lower_bound if first element is required |
| “`hi=mid-1` works for every binary search” | Depends on closed vs half-open interval | Keep endpoint conventions consistent |
| “Page numbers and offsets both start at 1” | Offset is count of skipped records from 0 | `offset=(page-1)*size` for 1-based page |
| “A day always ends at 23:59:59” | Sub-second precision exists; time zones have rules | Use next-day start boundary, half-open interval |
| “Byte count always equals character count” | UTF-8 and grapheme clusters vary in length | Clarify which unit is indexed |
| “Testing a few inputs proves no boundary bugs” | Bugs may trigger only on empty/start/end | Use boundary cases and loop invariants |

## 17. Self-Practice Exercises with Hints

### Exercise 1 — Counting Loop Iterations

For `n=5`, how many times do the following loops run? Which indices are generated?

```python
for i in range(n):        # A
    pass

for i in range(1, n + 1): # B
    pass

for i in range(n - 1):    # C
    pass
```

**Answer:** A generates `0,1,2,3,4` (5 times); B generates `1,2,3,4,5` (5 times, fits 1-based ordinals yet not 0-based array indices); C generates `0,1,2,3` (4 times).

### Exercise 2 — Converting Intervals

Given an array of length 10, take elements with indices from 3 **through** 7. Write the closed interval, half-open interval, and Python slice; compute element count.

**Answer:** `[3,7]` equals `[3,8)`, slice `a[3:8]`; there are `8-3=5` elements.

### Exercise 3 — Detecting a Search Bug

Given:

```python
def sai(a, x):
    for i in range(len(a) - 1):
        if a[i] == x:
            return i
    return -1
```

Give the shortest counterexample proving the function wrong, then fix it.

**Hint:** `a=[7]`, `x=7`. Loop `range(0)` never executes and returns `-1` instead of `0`. Fix to `range(len(a))`; also test `a=[]` and `a=[3,7]`.

### Exercise 4 — Tracing Binary Search

With `a=[1,3,3,7]`, trace `lower_bound` from Section 7 for `x=5` and `x=8`. Is the return value always a valid element index?

**Reference answer:** `lower_bound(a,5)=3`; `lower_bound(a,8)=4`. Value 4 equals array length, a **valid boundary**, yet **not an accessible element index**. When checking value presence, confirm `i < len(a)` before reading `a[i]`.

### Exercise 5 — Fixed-Length Windows

Given `a=[2,5,8,1]` and `k=3`. How many contiguous sub-windows of length 3 exist? List them and compute sums.

**Answer:** there are `4-3+1=2` windows: `[2,5,8]` summing to 15 and `[5,8,1]` summing to 14. Looping `range(n-k)` runs only once, losing the second window.

### Exercise 6 — Pagination

With 25 records, `size=10`, 1-based page numbers, compute `offset` and index intervals for pages 1, 2, 3, and 4; how many pages contain data?

**Answer:** offsets are `0,10,20,30`; data intervals are `[0,10),[10,20),[20,25)` and empty; there are **3** data pages.

### Exercise 7 — Time Intervals

An event is logged at `2026-11-30T00:00:00Z`. Does it belong to the `2026-11-29` daily report under `[2026-11-29T00:00:00Z,2026-11-30T00:00:00Z)`? What happens if `<=` is used for the end boundary?

**Answer:** the event **does not belong** to the 29th. If both days use `<=` at the end, an event at exact 00:00 risks being **counted on both days**. Half-open intervals keep adjacent reporting periods non-overlapping.

### Exercise 8 — Proving an Invariant

For the summation loop in Section 5, prove the three steps **initialization–maintenance–termination** for invariant “`tong` is the sum of elements in `[0,i)`”. Why does checking `i<n` **without incrementing `i`** break the termination proof?

**Hint:** without incrementing, `n-i` does not decrease after each iteration; the program can loop forever even though every `A[i]` access stays within valid range.

### Exercise 9 — Bounds in 2D Arrays

Given a 2-row, 3-column grid, list all valid index pairs; give the 4-way neighbors of cell `(1,2)` and explain why `rows` and `cols` must be checked separately.

**Answer:** cells `(0,0),(0,1),(0,2),(1,0),(1,1),(1,2)`. Cell `(1,2)` has valid neighbors `(0,2)` and `(1,1)`. Row 2 and column 3 do not exist.

## 18. Checklist Before Concluding a Program Is Correct

1. **Data domain:** does the list have `n` elements or 1-to-`n` ordinals? Can it be empty?
2. **Interval convention:** are start/end included or excluded? Which formula gives segment length?
3. **Safe access:** can every read/write `A[i]` be proven to satisfy `0 ≤ i < n`?
4. **Initialization:** do initial index and end boundary match the chosen convention?
5. **Loop condition:** are `<,≤,>,≥` checked accurately and at the right point?
6. **Update:** does the loop make progress and stop before any out-of-bounds access?
7. **Boundary cases:** were 0, 1, first/last elements, exact threshold values, and not-found tested?
8. **Units:** are indices counting elements, bytes, code points, graphemes, records, or timestamps?
9. **Convention conversion:** when connecting to APIs, SQL, or UIs, were 0-based/1-based and closed/open conversions done rightly?
10. **Invariant and postcondition:** when the algorithm halts, is it guaranteed to have processed everything needed and nothing extra?
11. **Practical limits:** were buffers, numeric types, allocations, time precision, and concurrent data considered?

**Remember:** off-by-one bugs are rarely solved sustainably by merely “adding or subtracting 1 until the error goes away”. **Define the index domain properly**, separate **elements** from **boundaries**, pick a consistent interval convention, and prove **initialization–maintenance–termination**. With those foundations, loops, searching, pagination, string processing, and system data tasks become far easier to verify, even as input sizes or runtime environments change.
