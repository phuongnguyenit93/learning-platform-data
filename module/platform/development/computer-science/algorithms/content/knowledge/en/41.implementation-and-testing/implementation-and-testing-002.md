# Indexing, Half-Open Intervals, and Boundary Management Rules

**Off-by-one errors** are a common reason why an algorithm that is conceptually right fails in implementation. They appear in loops, range queries, binary search, two pointers, prefix sums, segment trees, divide-and-conquer, Unicode string handling, matrix traversal, and partitioning work across workers.

One consistent convention drastically reduces this class of bugs: **represent algorithm ranges using half-open intervals [l,r)**, meaning **l is included and r is excluded**.

For an array of length n:

**0 ≤ l ≤ r ≤ n**.

- **Valid element indices:** 0..n−1.
- **Valid boundary positions:** 0..n.
- **Length of [l,r):** r−l.
- **Empty range:** l=r, including [n,n).
- **Full array:** [0,n).
- **Single element at i:** [i,i+1), with 0≤i<n.

This lesson belongs to **Implementation and Testing**, so the focus is not only mathematical notation but also **boundary-variable management rules, invariants and termination proofs, validation, 0-based/1-based index conversion, Java 17 API design, empty test cases, and independent oracles**.

A complete Java 17+ program demonstrates prefix sums, closed-interval conversion, binary search, slice/reverse, difference arrays, sliding windows, segment trees, and 2D prefix sums; sample output is verified via simulation and independent computation.

## 1. Element Indices vs. Cut Positions

Given an array of n=6:

~~~text
Elements:      a[0]   a[1]   a[2]   a[3]   a[4]   a[5]
Values:          3      -2      5      7      0     -4

Cut positions:  0      1      2      3      4      5      6
                |  3   | -2   |  5   |  7   |  0   | -4   |
~~~

There are **6 elements** but **7 cut positions**. The interval [l,r) contains the elements lying between cut position l and cut position r.

- [1,4) contains a[1],a[2],a[3].
- [0,6) contains all elements.
- [4,4) is empty.
- [6,6) is also empty and **valid**, even though **a[6] does not exist**.

Many bugs arise from treating **right boundary n** as an **element index**. It is simply the **point immediately after the last element**.

### Three Domains to Validate Separately

- Element index i: **0≤i<n**.
- Boundary b: **0≤b≤n**.
- Range [l,r): **0≤l≤r≤n**.

Do not use a single `checkIndex` function for all three.

## 2. Why Are Half-Open Intervals Easier to Maintain?

A half-open loop:

~~~java
for (int i = left; i < right; i++) {
    consume(a[i]);
}
~~~

Runs exactly **right−left times** for valid input.

- left=right: does not run.
- left=0,right=n: traverses the entire array.
- left=i,right=i+1: traverses a single element.

No special branches are needed when a range starts at 0 or ends at n.

### Splitting Without Overlapping Elements

For l≤m≤r:

**[l,r) = [l,m) ∪ [m,r)**.

Example:

~~~text
[0,6) = [0,2) joined with [2,6)
Left part:   elements 0,1
Right part:  elements 2,3,4,5
~~~

Element m belongs to the right part and is not counted twice. This provides a clean foundation for merge sort, block splitting, pagination, tree queries, and parallel partitioning.

**Note:** not every problem or library uses half-open intervals; the right practice is to **convert to one convention at the API boundary and use it consistently internally**.

## 3. Converting Between 0-Based, 1-Based, Closed, and Half-Open

Common specifications:

| Input | Included elements | Convert to 0-based [l,r) |
| --- | --- | --- |
| 0-based [l,r) | l..r−1 | Keep as-is |
| 0-based closed [l,r] | l..r | [l,r+1) |
| 1-based closed [L,R] | Lth..Rth | [L−1,R) |

Conversion conditions:

- 0-based closed: **0≤l≤r<n**.
- 1-based closed: **1≤L≤R≤n**.
- 0-based half-open: **0≤l≤r≤n**.

Example with:

~~~text
a = [3, -2, 5, 7, 0, -4]
~~~

- 0-based closed [2,4] = [5,7,0] = half-open [2,5).
- 1-based closed [2,5] = [−2,5,7,0] = half-open [1,5).
- 1-based closed [1,6] = full array [0,6).

### Validation Before Adding 1

Without first checking r<n, computing **r+1** can overflow for invalid `int` inputs. Safe rule:

1. Validate input **under its original convention**.
2. Convert boundaries only after validation succeeds.
3. Use half-open ranges inside internal algorithms.

For 1-based [L,R], turning R into an exclusive boundary does not require adding one again.

## 4. Empty, Single-Element, and Full-Array Ranges

These are the three minimum categories every range-handling function must define.

**Empty range [i,i):**

- Length 0.
- Must not read a[i].
- Sum equals 0.
- Element count equals 0.
- Sort/reverse/slice processes zero elements.
- [n,n) is also empty.

**Single-element range [i,i+1):**

- Length 1.
- Traverses exactly one element.
- Sum equals a[i].
- Reverse leaves order unchanged.

**Full array [0,n):**

- Length n.
- Last position read is n−1, not n.
- When n=0, the full array is also the empty range [0,0).

| n | Range | Valid? | Length |
| ---: | --- | :---: | ---: |
| 0 | [0,0) | Yes | 0 |
| 1 | [0,0) | Yes | 0 |
| 1 | [0,1) | Yes | 1 |
| 1 | [1,1) | Yes | 0 |
| 6 | [2,5) | Yes | 3 |
| 6 | [6,6) | Yes | 0 |
| 6 | [6,7) | No | — |
| 6 | [4,3) | No | — |
| 6 | [−1,1) | No | — |

If a test suite only tests [0,n) without testing [n,n), boundary coverage is incomplete.

## 5. Separate Helpers for Range and Index Validation

A helper for half-open ranges:

~~~java
static void checkRange(int n, int left, int right) {
    if (left < 0 || right < left || right > n) {
        throw new IndexOutOfBoundsException(
                "Expected 0 <= left <= right <= n");
    }
}
~~~

With nonnegative length n, these three conditions suffice to ensure 0≤left≤right≤n.

A helper for **element indices**:

~~~java
static void checkIndex(int n, int index) {
    if (index < 0 || index >= n) {
        throw new IndexOutOfBoundsException(index);
    }
}
~~~

### Why Not Silently Repair Invalid Input?

Automatically swapping left/right, clamping negative indices to 0, or clamping right to n can produce outputs inconsistent with the caller's intent and hide bugs.

If an application truly needs clamping, build **a separate API explicitly documented as clamping**. For exact index-query APIs, **rejecting invalid input** is usually easier to test and maintain.

## 6. Loop Invariant: Processed and Unprocessed Regions

For the loop:

~~~java
for (int i = left; i < right; i++) {
    consume(a[i]);
}
~~~

Invariant at the start of each iteration:

**[left,i) has been processed exactly once; [i,right) is unprocessed.**

Base case: when i=left, the processed region is empty.

Inductive step: process a[i], then increment i. The processed region becomes [left,i+1).

When i=right: the unprocessed region is empty, and the result covers exactly [left,right).

### Termination Condition

If written with `while`:

~~~text
i = left
while i < right:
    process a[i]
    i = i + 1
~~~

The distance **right−i** is a strictly decreasing nonnegative quantity. If `i` does not advance, the loop can run forever; if incremented before processing, it can skip `left` and read `right`.

## 7. Moving Both Boundaries of a Sliding Window [L,R)

Many algorithms maintain a current window:

**a[L],a[L+1],...,a[R−1]**.

Standard transitions:

~~~text
Expand left:   add(--L)
Expand right:  add(R++)
Shrink left:   remove(L++)
Shrink right:  remove(--R)
~~~

At each add/remove step, statistical state (sum, frequency, distinct count...) must stay synchronized with the boundaries.

A safe way to transition from current window [L,R) to [l,r), even for disjoint intervals:

~~~text
while L > l:  add(--L)
while R < r:  add(R++)
while L < l:  remove(L++)
while R > r:  remove(--R)
~~~

**Expanding before shrinking** prevents removing an element not yet inside the window.

For example, currently [0,2), moving to [5,5). Shrinking L to 5 while R is still 2 would try to remove nonresident elements a[2],a[3],a[4]. With the order above, we expand R to 5 first and then shrink L to 5.

### Preconditions of Each Operation

- `add(--L)` only when L−1 is a valid position.
- `add(R++)` only when R<n.
- `remove(L++)` only when L<R.
- `remove(--R)` only when L<R.

A useful invariant is that **`freq[v]` accurately reflects the count of value `v` in [L,R)**, not merely that variables L/R hold the target numbers.

## 8. Prefix Sums with P Having n+1 Elements

Given `a` of length n:

**P[0]=0**.

**P[i+1]=P[i]+a[i]**.

Then:

**sum([l,r))=P[r]−P[l]**.

Example:

~~~text
a = [3, -2, 5, 7, 0, -4]
P = [0, 3, 1, 6, 13, 13, 9]

sum([1,5)) = 13 - 3 = 10
sum([2,2)) = 1 - 1 = 0
sum([0,6)) = 9 - 0 = 9
~~~

P[6] is valid because P has length 7, even though a[6] does not exist.

### Closed Intervals

0-based closed [l,r]:

**P[r+1]−P[l]**.

1-based closed [L,R]:

**P[R]−P[L−1]**.

Validate under the original contract before converting.

### Trade-offs

Prefix sums build in O(n) and query in O(1) on static data. If `a` is modified, the old prefix array is a **stale snapshot**; it must be updated/rebuilt or replaced with a dynamic structure.

## 9. Difference Arrays Using Exactly Two Cut Positions

To add Δ to every element in [l,r) when multiple updates are batched before materialization, create a difference array D of length n+1, initially 0:

**D[l]+=Δ**.

**D[r]−=Δ**.

Sweeping left to right, the cumulative sum of D gives the delta to add to each a[i].

Example:

~~~text
Initial a: [3, -2, 5, 7, 0, -4]

Add +3 on [1,4)
Add -2 on [3,6)

Result:    [3, 1, 8, 8, -2, -6]
~~~

The element at index=4 does not receive +3 because r=4 is **exclusive**. The element at index=3 receives both updates.

### D[n] and Empty Ranges

For r=n, D[n] serves as an end marker, even though restoring a[0..n−1] never applies D[n] to any element.

For l=r, the update changes no data. Both writes D[l]+=Δ and D[r]−=Δ can be skipped.

A difference array does not natively support O(1) sum queries interleaved with updates; it fits workloads where **updates are known upfront and the final array is materialized afterward**.

## 10. Lower Bound: Binary Search on the Boundary Domain

Suppose `a` is sorted in **nondecreasing** order. **lowerBound(target)** is the first index i such that:

**a[i]≥target**.

If no element satisfies this, the answer is **n**, representing the trailing insertion point.

~~~java
int lo = 0;
int hi = a.length;

while (lo < hi) {
    int mid = lo + (hi - lo) / 2;

    if (a[mid] < target) {
        lo = mid + 1;
    } else {
        hi = mid;
    }
}

return lo;
~~~

### Why Is hi=n Valid?

lo/hi are **boundaries of the candidate region**, not necessarily element indices to be read. Whenever lo<hi, midpoint is strictly less than hi≤n, so a[mid] is valid. When lo=hi=n, the loop stops before reading a[n].

### Why hi=mid, Not mid−1?

When a[mid]≥target, mid **may still be the first element** satisfying the condition, so it must be retained. Conversely, when a[mid]<target, mid is eliminated and lo moves to mid+1.

## 11. Invariant and Termination Proof of Binary Search

For lower bound on a sorted array:

- Every i<lo has a[i]<target.
- Every i≥hi with i<n has a[i]≥target.
- The boundary answer lies in **[lo,hi]**.

Base case: lo=0,hi=n; both classified regions are empty.

If a[mid]<target, by sortedness every i≤mid is also smaller than target: set lo=mid+1.

If a[mid]≥target, by sortedness every i≥mid is also ≥target: set hi=mid.

When lo<hi, we have lo≤mid<hi. Both branches strictly reduce **hi−lo**, so the algorithm terminates at lo=hi, which is the exact lower bound.

### Infinite Loop Bug When Using lo=mid

When hi=lo+1, mid=lo. If the failing branch uses lo=mid, no progress is made and the loop can run forever.

One must use **lo=mid+1** in this variant, unless the entire invariant and loop condition are redesigned.

### Midpoint and Overflow

**mid=lo+(hi−lo)/2** is safer than (lo+hi)/2 when lo,hi are nonnegative indices/boundaries in [0,n] with hi≥lo.

When searching over a wide signed coordinate range that may be negative or where hi−lo exceeds `int`, handle numeric types and overflow separately. No single simple midpoint formula is safe for every arbitrary domain without checking assumptions.

## 12. Upper Bound and Equal Range for Target

**upperBound(target)** is the first position i where:

**a[i]>target**.

Use the same binary search, changing the branch condition:

~~~java
if (a[mid] <= target) {
    lo = mid + 1;
} else {
    hi = mid;
}
~~~

Given:

~~~text
a = [-3, -1, 0, 0, 2, 2, 5]
idx:  0   1  2  3  4  5  6
~~~

- lowerBound(2)=4.
- upperBound(2)=6.
- All elements equal to 2 lie in **[4,6)**.
- Count of occurrences of 2 = 6−4=2.
- lowerBound(4)=6.
- upperBound(8)=7.

Java's **`Arrays.binarySearch`** does not guarantee returning **the first position of a duplicate group**. If both equal-range boundaries are needed, implement lower/upper bound according to contract; do not treat an arbitrary matching index as a lower bound.

## 13. Two Pointers on Nonnegative Arrays

Consider **counting nonempty subarrays with sum ≤K** when every a[i]≥0.

Maintain a window of elements [left,right+1) right after adding a[right]:

~~~text
if K < 0:
    return 0

left = 0
sum = 0
count = 0

for right = 0 .. n-1:
    sum += a[right]

    while sum > K:
        sum -= a[left]
        left++

    count += right-left+1
~~~

Once sum ≤K, every subarray ending at `right` and starting from `left` up to `right` qualifies, because dropping nonnegative elements cannot increase the sum.

There are exactly **right−left+1** valid subarrays ending at `right`.

### Why Must Nonnegativity Be Checked?

If an element is negative, removing it from the left can **increase the sum**. Monotonicity for advancing `left` no longer holds; the algorithm may miscount.

### Case a[right]>K

If an element exceeds K, `left` can advance to `right+1`. The window is then empty, and the number of new subarrays is:

**right−left+1=0**.

That is the correct result, not a bug.

## 14. Zero Elements Example in Sliding Window

Given:

~~~text
a = [1, 2, 1, 0]
~~~

Number of nonempty subarrays with sum ≤K:

| K | Subarray Count |
| ---: | ---: |
| −1 | 0 |
| 0 | 1 |
| 1 | 4 |
| 3 | 8 |
| 5 | 10 |

For K=3:

- Starting at index 0: 2 subarrays.
- Starting at index 1: 3 subarrays.
- Starting at index 2: 2 subarrays.
- Starting at index 3: 1 subarray.

Total **8**.

The trailing zero creates additional subarrays that share the same sum but have **different boundary pairs [l,r)**. Do not merge them into one merely because their sum values match.

For n=4, the total number of **nonempty** subarrays is n(n+1)/2=10; K=5 is already at least the total sum of the sequence, so all 10 subarrays qualify.

## 15. Iterative Segment Tree with [l,r) Queries

An **array-backed segment tree** can store n leaves at indices:

**n,n+1,...,2n−1**.

A range sum query [l,r) becomes:

**L=l+n, R=r+n**.

While L<R:

- If L is odd, add tree[L] and L++.
- If R is odd, decrement R first and then add tree[R].
- Move both boundaries to their parents via L>>=1 and R>>=1.

~~~text
sum = 0
L = l+n
R = r+n

while L < R:
    if L odd:
        sum += tree[L]
        L++

    if R odd:
        R--
        sum += tree[R]

    L = L/2
    R = R/2
~~~

### Why Must --R Happen Before Reading tree[R]?

R is an **exclusive boundary**, so the node immediately to the left of R belongs to the queried range. Reading tree[R] could pick a node outside the query.

### Point Update

Use a **valid index 0≤i<n**, update leaf tree[n+i], and recompute ancestors upward. Do not use `checkRange` to validate an element index because it permits boundary n.

### n=0

For a tree of length 0, query [0,0) can be defined to return 0 because the loop is skipped. Any `set(index,...)` call must be rejected.

## 16. Divide-and-Conquer with Two Disjoint Subranges

A function processing [l,r) typically chooses:

**m=l+floor((r−l)/2)**.

Splitting into:

**[l,m)** and **[m,r)**.

When r−l≥2, both subranges are strictly smaller than the parent range, allowing safe recursion.

**Base case:** r−l≤1.

### Why Is It Easy to Prove?

- No element is omitted.
- No element is duplicated across both branches.
- Sum of child lengths = (m−l)+(r−m)=r−l.
- When length≥2, both children are shorter.

### Mixing Conventions Bug

Calling [l,m] and [m,r] closed-style while the rest of the code uses half-open can process element m twice. If using closed intervals [l,r], split into [l,m] and [m+1,r] with matching base cases.

**Never take formulas from two different conventions and splice half of one with half of the other.**

## 17. Intersection and Length of Intervals

Given A=[l₁,r₁), B=[l₂,r₂).

Set:

**L=max(l₁,l₂)**.

**R=min(r₁,r₂)**.

If L<R, the intersection is [L,R). If L≥R, the intersection is empty.

Intersection length:

**max(0,R−L)**.

Example:

~~~text
A = [1,5), B = [3,7)
Intersection = [3,5), length=2

A = [1,3), B = [3,6)
Intersection = empty, length=0
~~~

The two intervals [1,3) and [3,6) **touch at boundary 3** without sharing any element. Hence they can be merged into [1,6) without overlap.

### Time and Continuous Coordinates

For timestamp intervals [start,end), the length end−start measures **duration**, not event count. Do not equate integer position counts with continuous time or record counts when domains differ.

## 18. 2D Prefix Sums Using Half-Open Ranges on Both Axes

For a rows×cols matrix, the rectangle:

**[top,bottom)×[left,right)**

consists of cells with top≤row<bottom and left≤col<right.

Preconditions:

**0≤top≤bottom≤rows**.

**0≤left≤right≤cols**.

Cell count:

**(bottom−top)(right−left)**.

The 2D prefix table P has dimensions (rows+1)×(cols+1). Then:

**rectSum = P[bottom][right]−P[top][right]−P[bottom][left]+P[top][left]**.

Example:

~~~text
1 2 3
4 5 6
7 8 9

[0,2) x [1,3):
2 3
5 6

Sum = 16
~~~

Rectangle [1,3)×[0,2) has sum 24; rectangle [2,2)×[0,3) has sum 0 because its height is 0.

A formula using exclusive bottom/right along both axes avoids adding 1 on each axis. If inputs are closed rectangles, convert all four boundaries per contract before computing.

## 19. Java APIs Using From-Inclusive / To-Exclusive

Familiar Java 17 APIs:

| API | Convention |
| --- | --- |
| `Arrays.copyOfRange(a,from,to)` | [from,to) |
| `Arrays.sort(a,from,to)` | [from,to) |
| `Arrays.fill(a,from,to,value)` | [from,to) |
| `Arrays.binarySearch(a,from,to,key)` | Search within [from,to) |
| `String.substring(begin,end)` | [begin,end) by UTF-16 code units |
| `List.subList(from,to)` | [from,to), typically view-backed |
| `IntStream.range(start,end)` | Exclusive end |
| `IntStream.rangeClosed(start,end)` | Inclusive end |

### `copyOfRange` Can Be Surprising

For primitive array overloads, **`Arrays.copyOfRange`** can **pad with default values** when `to` exceeds source length instead of rejecting immediately. If your contract requires the range to stay strictly within the array, call `checkRange` before copying.

### `subList` Can Be a View

`List.subList` typically returns a **view backed by the original list**, not an independent copy by default. When a snapshot is needed:

~~~java
List<Integer> snapshot =
        new ArrayList<>(source.subList(left, right));
~~~

Distinguish a **view** from a **copy**, especially when callers can mutate or structurally modify the original list.

## 20. UTF-16 Strings and Unicode Character Boundaries

Many Java `String` APIs index by **UTF-16 code units**, not Unicode code points or grapheme clusters.

Example:

~~~text
String: "A😀B"

UTF-16 units:
A  = 1 unit
😀 = 2 units
B  = 1 unit

String.length() = 4
codePointCount(0,length()) = 3
~~~

**`substring(1,3)`** extracts the exact two code units representing the emoji. However, **`substring(1,2)`** splits a surrogate pair, yielding a string with an unpaired surrogate.

When code-point semantics are required, convert code-point offsets to UTF-16 offsets using methods such as **`offsetByCodePoints`** before calling `substring`. For "user-perceived characters," even code points may not suffice: a grapheme can combine multiple code points.

**[l,r) is meaningless until the index unit is specified**: byte, UTF-16 unit, code point, grapheme, pixel, record, or timestamp.

## 21. Pagination: Last Batch Without Overflow

Processing n elements in batch size k>0 can use:

**[start,end)**, with:

**end=min(n,start+k)**.

To avoid `start+k` overflowing on large `int` domains, write:

**end=start+min(k,n−start)**

when 0≤start≤n and k>0.

~~~text
start = 0

while start < n:
    end = start + min(k, n-start)
    process [start,end)
    start = end
~~~

Invariant: [0,start) has been processed once; [start,n) is unprocessed. Since k>0, `start` advances strictly whenever start<n.

If n is divisible by k, the last iteration ends right at start=n without producing an empty [n,n) batch. If n is not divisible by k, the final batch is shorter.

When reading a stream of unknown length n, rely on **the actual number of bytes/records successfully read**; do not process stale buffer tails from previous reads.

## 22. Partitioning n Elements Across p Workers

When dividing work across p>0 workers, worker b receives:

**start_b=floor(b·n/p)**.

**end_b=floor((b+1)·n/p)**.

For b=0,...,p−1, these half-open segments:

- Are contiguous.
- Do not overlap.
- Union to [0,n).
- May be empty if p>n.

In Java, compute the product using `long` first:

~~~java
int start = (int) ((long) b * n / p);
int end = (int) ((long) (b + 1) * n / p);
~~~

instead of `b*n/p`, whose `int` multiplication can overflow.

There is no write-write overlap across disjoint segments **provided** each worker writes only to its assigned range. This alone does not guarantee thread safety if unsynchronized shared counters, caches, or shared object states exist.

## 23. Reversing a Range While Preserving Both Outer Sides

Reverse [l,r) using two element-index pointers:

~~~text
i = l
j = r-1

while i < j:
    swap(a[i], a[j])
    i++
    j--
~~~

Example:

~~~text
Before: [3, -2, 5, 7, 0, -4]
Reverse [1,5)
After:  [3, 0, 7, 5, -2, -4]
~~~

a[0] and a[5] remain unchanged.

### Reverse Invariant

After each step, the processed positions at both ends of the range hold their final reversed values, while the unprocessed middle shrinks.

If l=r, j=r−1 is less than i, so the loop does not run; **a[-1] is never accessed** because the i<j guard prevents it.

### Sort Is Also a Range Operation

`Arrays.sort(a,l,r)` sorts [l,r). If the specification asks to sort the **closed range [l,r]**, validate first and then call `Arrays.sort(a,l,r+1)`.

## 24. Validating Contracts at API Boundaries

Bugs often appear where two system layers use different conventions:

- UI receives 1-based closed intervals.
- Business logic uses 0-based half-open intervals.
- Database API accepts offset and length.
- File API accepts byte offset and byte count.
- HTTP headers or log windows follow separate timestamp rules.

If each layer independently adds/subtracts offsets, it is easy to **convert twice** or **forget to convert**.

### Design Guidelines

- Name parameters clearly: **startInclusive**, **endExclusive**, or **offset**, **length**.
- Convert inputs to canonical [l,r) at a single boundary point.
- Call `checkRange` where untrusted data enters.
- Document empty behavior and error policies clearly.
- Never mix inclusive and exclusive conventions across comments and code.

When accepting `offset,length`:

**right=offset+length**,

check first:

**0≤offset≤n** and **0≤length≤n−offset**,

and only then compute `right`. This prevents overflow from adding prior to validation.

### Time Windows

[start,end) works well for log buckets: an event occurring exactly at `end` belongs to the next bucket, avoiding double-counting between adjacent intervals. However, timezones/DST and timestamp definitions must still be handled separately.

## 25. Aggregating an Empty Range Does Not Always Yield 0

For operations with an **identity**, the empty-range result is naturally the identity:

- Sum: 0.
- Product: 1.
- XOR: 0.
- Count: 0.
- String concatenation: empty string.

However, some aggregates lack a standard value on empty ranges:

- Min: may return `Optional.empty`, +∞ sentinel, or throw.
- Average: denominator 0, needs an explicit contract.
- Median/mode: may be undefined.
- Max: may use −∞ sentinel or reject empty input.

**Index validity of an empty range** does not force every aggregate function to **return 0**. If the problem requires nonempty inputs, specify precondition **left<right** and enforce it.

## 26. Standalone Java 17+ Program

The program consistently uses **[left,right)** in all internal functions. Components demonstrated:

- `checkRange`/`checkIndex`: distinguishing boundaries from element indices.
- `prefix`, `sumRange`, `inclusiveSum`, `oneBasedInclusiveSum`.
- `slice`, `reverseRange`, and `lowerBound`/`upperBound`.
- `rangeAddAll` using a difference array.
- `countAtMostNonNegative` assuming a nonnegative array.
- Iterative `SegmentTree` supporting point `set` and range sum.
- `prefix2D`/`rectangleSum` for half-open rectangles.
- `main` printing examples and verifying invalid [4,3) is rejected.

**Filename: HalfOpenBoundaryDemo.java**

~~~java
import java.util.Arrays;
import java.util.Objects;

public class HalfOpenBoundaryDemo {

    static void checkRange(int n, int left, int right) {
        if (left < 0 || right < left || right > n) {
            throw new IndexOutOfBoundsException(
                    "Expected 0 <= left <= right <= n");
        }
    }

    static void checkIndex(int n, int index) {
        if (index < 0 || index >= n) {
            throw new IndexOutOfBoundsException(index);
        }
    }

    static long[] prefix(int[] a) {
        Objects.requireNonNull(a, "a");
        long[] p = new long[a.length + 1];

        for (int i = 0; i < a.length; i++) {
            p[i + 1] = p[i] + a[i];
        }

        return p;
    }

    static long sumRange(
            long[] p, int left, int right) {
        Objects.requireNonNull(p, "p");
        checkRange(p.length - 1, left, right);
        return p[right] - p[left];
    }

    // Converts a 0-based inclusive [left,right] range.
    static long inclusiveSum(
            long[] p, int left, int right) {
        Objects.requireNonNull(p, "p");
        int n = p.length - 1;

        if (left < 0 || right < left || right >= n) {
            throw new IndexOutOfBoundsException(
                    "Invalid inclusive range");
        }

        return sumRange(p, left, right + 1);
    }

    // Converts a 1-based inclusive [L,R] range.
    static long oneBasedInclusiveSum(
            long[] p, int left1, int right1) {
        Objects.requireNonNull(p, "p");
        int n = p.length - 1;

        if (left1 < 1 || right1 < left1
                || right1 > n) {
            throw new IndexOutOfBoundsException(
                    "Invalid 1-based inclusive range");
        }

        return sumRange(p, left1 - 1, right1);
    }

    static int[] slice(
            int[] a, int left, int right) {
        Objects.requireNonNull(a, "a");
        checkRange(a.length, left, right);
        return Arrays.copyOfRange(a, left, right);
    }

    static void reverseRange(
            int[] a, int left, int right) {
        Objects.requireNonNull(a, "a");
        checkRange(a.length, left, right);

        int i = left;
        int j = right - 1;

        while (i < j) {
            int temp = a[i];
            a[i] = a[j];
            a[j] = temp;
            i++;
            j--;
        }
    }

    static int lowerBound(
            int[] sorted, int target) {
        Objects.requireNonNull(sorted, "sorted");
        int lo = 0;
        int hi = sorted.length;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;

            if (sorted[mid] < target) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }

        return lo;
    }

    static int upperBound(
            int[] sorted, int target) {
        Objects.requireNonNull(sorted, "sorted");
        int lo = 0;
        int hi = sorted.length;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;

            if (sorted[mid] <= target) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }

        return lo;
    }

    // Each update triple is [left,right,delta].
    static long[] rangeAddAll(
            int[] input, int[][] updates) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(updates, "updates");

        int n = input.length;
        long[] diff = new long[n + 1];

        for (int[] u : updates) {
            if (u == null || u.length != 3) {
                throw new IllegalArgumentException(
                        "Each update needs 3 integers");
            }

            int left = u[0];
            int right = u[1];
            long delta = u[2];

            checkRange(n, left, right);

            if (left == right || delta == 0) {
                continue;
            }

            diff[left] += delta;
            diff[right] -= delta;
        }

        long[] out = new long[n];
        long running = 0L;

        for (int i = 0; i < n; i++) {
            running += diff[i];
            out[i] = input[i] + running;
        }

        return out;
    }

    // Counts nonempty subarrays with sum <= limit.
    // All input values must be nonnegative.
    static long countAtMostNonNegative(
            int[] a, long limit) {
        Objects.requireNonNull(a, "a");

        for (int value : a) {
            if (value < 0) {
                throw new IllegalArgumentException(
                        "Two pointers require nonnegative values");
            }
        }

        if (limit < 0) {
            return 0L;
        }

        int left = 0;
        long sum = 0L;
        long count = 0L;

        for (int right = 0; right < a.length; right++) {
            sum += a[right];

            while (sum > limit) {
                sum -= a[left++];
            }

            count += right - left + 1L;
        }

        return count;
    }

    static final class SegmentTree {
        private final int n;
        private final long[] tree;

        SegmentTree(int[] a) {
            Objects.requireNonNull(a, "a");
            n = a.length;
            tree = new long[2 * n];

            for (int i = 0; i < n; i++) {
                tree[n + i] = a[i];
            }

            for (int i = n - 1; i > 0; i--) {
                tree[i] = tree[2 * i] + tree[2 * i + 1];
            }
        }

        void set(int index, int value) {
            checkIndex(n, index);

            int pos = n + index;
            tree[pos] = value;

            for (pos >>= 1; pos > 0; pos >>= 1) {
                tree[pos] =
                        tree[2 * pos] + tree[2 * pos + 1];
            }
        }

        long sumRange(int left, int right) {
            checkRange(n, left, right);

            int l = left + n;
            int r = right + n;
            long result = 0L;

            while (l < r) {
                if ((l & 1) != 0) {
                    result += tree[l++];
                }

                if ((r & 1) != 0) {
                    result += tree[--r];
                }

                l >>= 1;
                r >>= 1;
            }

            return result;
        }
    }

    static long[][] prefix2D(int[][] grid) {
        Objects.requireNonNull(grid, "grid");
        int rows = grid.length;
        int cols = rows == 0
                ? 0 : Objects.requireNonNull(
                        grid[0], "grid row").length;

        for (int[] r : grid) {
            if (r == null || r.length != cols) {
                throw new IllegalArgumentException(
                        "Grid must be rectangular");
            }
        }

        long[][] p = new long[rows + 1][cols + 1];

        for (int row = 0; row < rows; row++) {
            for (int col = 0; col < cols; col++) {
                p[row + 1][col + 1] =
                        grid[row][col]
                        + p[row][col + 1]
                        + p[row + 1][col]
                        - p[row][col];
            }
        }

        return p;
    }

    static long rectangleSum(
            long[][] p,
            int top, int bottom,
            int left, int right) {
        int rows = p.length - 1;
        int cols = p[0].length - 1;

        checkRange(rows, top, bottom);
        checkRange(cols, left, right);

        return p[bottom][right]
                - p[top][right]
                - p[bottom][left]
                + p[top][left];
    }

    public static void main(String[] args) {
        int[] a = {3, -2, 5, 7, 0, -4};
        long[] p = prefix(a);

        System.out.println("Array: "
                + Arrays.toString(a));
        System.out.println("Prefix: "
                + Arrays.toString(p));
        System.out.println("Sum [1,5): "
                + sumRange(p, 1, 5));
        System.out.println("Inclusive [2,4]: "
                + inclusiveSum(p, 2, 4));
        System.out.println("One-based [2,5]: "
                + oneBasedInclusiveSum(p, 2, 5));
        System.out.println("Empty [3,3): "
                + sumRange(p, 3, 3));
        System.out.println("Tail [6,6): "
                + sumRange(p, 6, 6));
        System.out.println("Full [0,6): "
                + sumRange(p, 0, 6));

        System.out.println("Slice [2,5): "
                + Arrays.toString(slice(a, 2, 5)));

        int[] reversed = a.clone();
        reverseRange(reversed, 1, 5);
        System.out.println("Reverse [1,5): "
                + Arrays.toString(reversed));

        int[] sorted = {-3, -1, 0, 0, 2, 2, 5};
        System.out.println("lowerBound(2): "
                + lowerBound(sorted, 2));
        System.out.println("upperBound(2): "
                + upperBound(sorted, 2));
        System.out.println("Equal range for 2: ["
                + lowerBound(sorted, 2) + ","
                + upperBound(sorted, 2) + ")");
        System.out.println("lowerBound(4): "
                + lowerBound(sorted, 4));
        System.out.println("upperBound(8): "
                + upperBound(sorted, 8));

        long[] after = rangeAddAll(
                a,
                new int[][] {
                        {1, 4, 3},
                        {3, 6, -2}
                });
        System.out.println("Range updates: "
                + Arrays.toString(after));

        System.out.println("At-most-3 subarrays: "
                + countAtMostNonNegative(
                        new int[] {1, 2, 1, 0}, 3));
        System.out.println("At-most-0 subarrays: "
                + countAtMostNonNegative(
                        new int[] {1, 2, 1, 0}, 0));

        SegmentTree tree = new SegmentTree(a);
        System.out.println("Tree sum [1,5): "
                + tree.sumRange(1, 5));
        tree.set(2, 10);
        System.out.println("Tree after set(2,10) [1,5): "
                + tree.sumRange(1, 5));
        System.out.println("Tree full after set: "
                + tree.sumRange(0, 6));

        int[][] grid = {
                {1, 2, 3},
                {4, 5, 6},
                {7, 8, 9}
        };
        long[][] rect = prefix2D(grid);

        System.out.println("2D [0,2)x[1,3): "
                + rectangleSum(rect, 0, 2, 1, 3));
        System.out.println("2D empty: "
                + rectangleSum(rect, 2, 2, 0, 3));

        System.out.println("Substring [1,4): "
                + "ABCDE".substring(1, 4));

        boolean rejected = false;
        try {
            checkRange(a.length, 4, 3);
        } catch (IndexOutOfBoundsException e) {
            rejected = true;
        }
        System.out.println("Invalid [4,3) rejected: "
                + rejected);
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 HalfOpenBoundaryDemo.java
java HalfOpenBoundaryDemo
~~~

**Expected stdout:**

~~~text
Array: [3, -2, 5, 7, 0, -4]
Prefix: [0, 3, 1, 6, 13, 13, 9]
Sum [1,5): 10
Inclusive [2,4]: 12
One-based [2,5]: 10
Empty [3,3): 0
Tail [6,6): 0
Full [0,6): 9
Slice [2,5): [5, 7, 0]
Reverse [1,5): [3, 0, 7, 5, -2, -4]
lowerBound(2): 4
upperBound(2): 6
Equal range for 2: [4,6)
lowerBound(4): 6
upperBound(8): 7
Range updates: [3, 1, 8, 8, -2, -6]
At-most-3 subarrays: 8
At-most-0 subarrays: 1
Tree sum [1,5): 10
Tree after set(2,10) [1,5): 15
Tree full after set: 14
2D [0,2)x[1,3): 16
2D empty: 0
Substring [1,4): BCD
Invalid [4,3) rejected: true
~~~

### Meaning of Each Function Group

**Prefix:** `long[]` P with n+1 elements, keeping an independent snapshot after construction.

**`inclusiveSum` and `oneBasedInclusiveSum`:** validate under the original convention before converting to [l,r).

**`slice`:** calls `checkRange` before `Arrays.copyOfRange`, preventing endpoints beyond length from being zero-padded.

**`lowerBound`/`upperBound`:** returns a valid boundary in [0,n], never reading a[n].

**`rangeAddAll`:** accumulates range updates into `diff`, then materializes the final result; does not handle interleaved queries.

**`countAtMostNonNegative`:** rejects negative elements, preserving the monotonicity precondition of two pointers.

**`SegmentTree`:** range query uses exclusive right boundary, point update uses `checkIndex`; n=0 allows empty query but disallows `set`.

**`prefix2D`:** rectangular matrix with zero-padded prefix row/column; empty rectangles yield sum 0.

The program uses **`int`** for element values and **`long`** for sums to avoid overflow in examples containing large `int` values. With `long` inputs or very many `long` updates, bounds must still be checked and `BigInteger` may be needed.

## 27. Designing Independent Testing Oracles

A direct range-sum oracle:

~~~text
bruteSum(a,l,r):
    answer = 0
    for i = l .. r-1:
        answer += a[i]
    return answer
~~~

Do not reuse the prefix formula itself in the oracle, because two implementations sharing the same bug can still agree.

### Cross-Checks

- Prefix: P[r]−P[l] matches `bruteSum`.
- Closed [l,r]: matches `bruteSum(a,l,r+1)`.
- 1-based [L,R]: matches `bruteSum(a,L−1,R)`.
- Slice: matches `a.slice(l,r)`.
- Reverse: [l,r) reversed, outside unchanged, reversing twice restores input.
- Lower bound: linear scan finding the first index with a[i]≥x.
- Upper bound: linear scan finding the first index with a[i]>x.
- Range add: apply each update directly onto a copy.
- Sliding window: enumerate all pairs 0≤l<r≤n and count subarrays with sum≤K.
- Segment tree: maintain a naive array, comparing after every `set`/`query`.
- Prefix 2D: nested row/column loops computing rectangle sums.

### Do Not Confuse Correctness with Performance

Correct binary search and segment trees require all three:

1. **Exact answers** matching the oracle.
2. **Shrinking search space / window** and valid invariants.
3. **Right complexity** O(log n) for loops requiring proof.

Random tests help uncover bugs but do not replace invariant proofs for all inputs.

## 28. Property-Based Testing: Identities That Must Hold

**Length:**

**length([l,r))=r−l**.

**Range splitting:**

For l≤m≤r:

**sum([l,r))=sum([l,m))+sum([m,r))**.

**Empty range:**

**sum([i,i))=0**, 0≤i≤n.

**Single element:**

**sum([i,i+1))=a[i]**, 0≤i<n.

**Reverse involution:**

**reverse(reverse(a,[l,r)),[l,r))=a**.

**Elements outside the range stay unchanged** after range reverse/sort.

**Binary search bounds:**

**0≤lowerBound(x)≤upperBound(x)≤n**.

**Difference array:**

After batch updates, the materialized array must match applying each update directly.

**Rectangle decomposition:**

For top≤mid≤bottom, rectangle sum equals the sum of the two rectangles split at `mid`.

**Invalid input rejection:**

`checkRange` must reject l<0, r>n, or l>r instead of returning a clamped value.

### Empty and Single-Element Cases

n=0 and n=1 are high-value test cases because they expose implementations that implicitly assume a first or last element always exists.

## 29. Boundary Case Checklist for Code Reviews

1. n=0: only [0,0) is valid.
2. n=1: [0,0), [0,1), [1,1).
3. [0,n): entire array.
4. [n,n): trailing empty range.
5. [i,i): middle empty range.
6. [i,i+1): single element.
7. l>r: reject.
8. l<0 or r>n: reject.
9. 0-based closed with r=n−1: converts to right=n.
10. 1-based closed with L=1,R=n: converts to [0,n).
11. All-negative sequence: prefix still works; nonnegative two pointers rejects.
12. All-zero sequence: sliding window must count distinct subarrays.
13. `Integer.MIN_VALUE` and `Integer.MAX_VALUE`: `long` sum.
14. Empty sorted array: lower=upper=0.
15. Sorted array of all duplicates: lower=0,upper=n for that target.
16. Target smaller than all elements: lower=0.
17. Target larger than all elements: lower=upper=n.
18. Reverse empty and singleton ranges: input unchanged.
19. Reverse full array: swaps properly.
20. Range add [n,n): unchanged.
21. Range add [0,n): updates all elements.
22. Segment tree n=0: query 0, `set` rejected.
23. Prefix2D with 0 rows or 0 columns: empty rectangle.
24. Ragged matrix: reject if rectangular contract applies.
25. String containing surrogate pairs: do not split when code points are required.
26. Pagination when n is divisible by k: no extra empty batch.
27. Pagination when n is not divisible by k: shorter final batch.
28. Splitting across p workers with p>n: empty ranges remain valid.
29. Snapshots remain unaffected when callers mutate inputs.
30. Test many random ranges against a direct oracle that shares no code.

## 30. Common Mistakes and Fixes

1. **Using `i<=right` for `[left,right)`:** reads past into element `right`.
2. **Using `i<right` for closed `[left,right]`:** drops the last element.
3. **Confusing `length` with `lastIndex`:** for n elements, `lastIndex=n−1`.
4. **Treating boundary n as an element index:** `a[n]` causes an error.
5. **Rejecting `[n,n)` even though it is valid:** `checkRange` must allow `right=n`.
6. **Using `P[r]−P[l]` for a closed interval:** omits `a[r]`.
7. **Converting 1-based [L,R] to [L,R+1):** shifts both boundaries wrongly.
8. **Computing `r+1` before validation:** can overflow.
9. **Clamping invalid data without a contract:** masks bugs.
10. **Using i=1 as the first Java array element:** 1-based off-by-one.
11. **Splitting into [l,m] and [m,r] under half-open convention:** overlaps at m.
12. **Recursive branch not strictly smaller than parent range:** infinite recursion risk.
13. **Lower bound using `lo=mid` when mid fails:** loop stalls.
14. **Lower bound using `hi=mid−1`:** can discard the answer.
15. **Computing midpoint as `(lo+hi)/2` with large `int`s:** overflow.
16. **Treating insertion point n as element `a[n]`.**
17. **Assuming `Arrays.binarySearch` returns the first occurrence of duplicates.**
18. **Expanding R without adding the old `a[R]`.**
19. **Shrinking R via `remove(R--)` instead of `remove(--R)`.**
20. **Shrinking L before expanding R across disjoint intervals:** removes nonresident elements.
21. **Using nonnegative sliding window on negative data:** breaks monotonicity.
22. **Adding one subarray when an element exceeds K:** actual count may be 0.
23. **Skipping ranges containing zeros because sums match:** miscounts subarrays.
24. **Allocating only n slots in a difference array and writing `D[n]`:** out of bounds.
25. **Adding instead of subtracting at `D[r]` in a difference array.**
26. **Not skipping `l=r` updates to avoid redundant writes.**
27. **Segment tree reading `tree[R]` when R is exclusive.**
28. **Allowing `index=n` in point updates:** invalid.
29. **Sorting a range via `Arrays.sort(a,l,r)` and expecting r to be included.**
30. **Mistaking `Arrays.copyOfRange` zero-padding for `to>length` as validation.**
31. **Confusing `subList` with an independent copy.**
32. **`substring` splitting a surrogate pair.**
33. **Treating code-point indices as UTF-16 code-unit indices.**
34. **Prefix2D mixing row/column or omitting `+P[top][left]`.**
35. **Leaving empty rectangle behavior undefined.**
36. **Pagination with batch size 0:** loop never advances.
37. **Computing `start+k` or `b*n/p` in `int` without overflow checks.**
38. **Multiple workers processing the end of the previous chunk:** duplicate work / data race.
39. **Using `checkRange` for element indices:** accidentally permits `index=n`.
40. **Returning 0 for min/average of an empty range without a contract.**
41. **Assuming `long` sum suffices for arbitrary `long` inputs.**
42. **Testing only random inputs while ignoring n=0, n=1 boundaries.**
43. **Comparing two identical implementations:** likely to share bugs.
44. **Failing to prove the loop shrinks the candidate domain:** infinite loop risk.
45. **Comments saying inclusive endpoints while code runs exclusive.**
46. **Structurally modifying the backing `List` while a `subList` view is still in use:** undefined/unexpected behavior.
47. **Using closed time windows [start,end] for adjacent buckets:** can double-count boundary events.
48. **Confusing byte, code-unit, and code-point index units:** breaks string slicing.

## 31. Practice Exercises with Answers

**Q1.** For an array of n=7, how many valid element indices and boundaries exist?  
**Answer:** 7 element indices 0..6, 8 boundaries 0..7.

**Q2.** Length of [2,6)?  
**Answer:** 4.

**Q3.** Is [n,n) valid?  
**Answer:** Yes, the trailing empty range.

**Q4.** Is a[n] valid?  
**Answer:** No.

**Q5.** Convert 0-based closed [2,5] to half-open?  
**Answer:** [2,6).

**Q6.** Convert 1-based closed [2,5] to 0-based half-open?  
**Answer:** [1,5).

**Q7.** Given a=[3,−2,5,7,0,−4], what is sum[1,5)?  
**Answer:** 10.

**Q8.** Sum of 0-based closed [2,4]?  
**Answer:** 12.

**Q9.** Prefix array of sample `a`?  
**Answer:** [0,3,1,6,13,13,9].

**Q10.** Why is P[6] valid even though a[6] is invalid?  
**Answer:** P has length n+1, whereas `a` has length n.

**Q11.** Adding +3 on [1,4) updates `diff` where?  
**Answer:** D[1]+=3 and D[4]−=3.

**Q12.** Shrinking R in a half-open window must remove which element?  
**Answer:** R−1, using `remove(--R)`.

**Q13.** `lowerBound(2)` on [-3,−1,0,0,2,2,5]?  
**Answer:** 4.

**Q14.** `upperBound(2)` on the same array?  
**Answer:** 6.

**Q15.** How many elements equal 2?  
**Answer:** 2.

**Q16.** If no element is ≥target, what does `lowerBound` return?  
**Answer:** n.

**Q17.** Why must `lowerBound` set `lo=mid+1` when `a[mid]<target`?  
**Answer:** `mid` definitely cannot be the answer, and the search space must shrink.

**Q18.** Reversing [1,5) of sample `a` yields what?  
**Answer:** [3,0,7,5,−2,−4].

**Q19.** Intersection of [1,3) and [3,6)?  
**Answer:** Empty.

**Q20.** Splitting [0,8) at m=4?  
**Answer:** [0,4) and [4,8).

**Q21.** How many nonempty subarrays of [1,2,1,0] have sum≤3?  
**Answer:** 8.

**Q22.** If negative numbers exist, is nonnegative two pointers still guaranteed correct?  
**Answer:** Not guaranteed; a different suitable algorithm must be used.

**Q23.** Rectangle [0,2)×[1,3) of grid 1..9 row-by-row?  
**Answer:** 16.

**Q24.** Does `Arrays.sort(a,from,to)` include element `to`?  
**Answer:** No.

**Q25.** Can `String.substring` cut an emoji in the middle of a surrogate pair?  
**Answer:** Yes, if the index falls between the two UTF-16 code units.

**Q26.** Formula for dividing work across p workers?  
**Answer:** Worker b gets [floor(bn/p),floor((b+1)n/p)).

**Q27.** Once pagination reaches start=n, should it process [n,n) too?  
**Answer:** No, the `while start<n` loop must terminate.

**Q28.** Is min of an empty range automatically 0?  
**Answer:** No; it requires an identity/sentinel/exception per contract.

**Q29.** Most important cases when unit testing ranges?  
**Answer:** n=0, [0,n), [n,n), [i,i+1), and invalid bounds.

**Q30.** What should an oracle for lower/upper bound do?  
**Answer:** Linearly scan to find the first position satisfying the condition.

## 32. Final Verification Checklist

1. **What is the index unit?** Element, byte, code unit, code point, pixel, or timestamp?
2. **Is input 0-based or 1-based?**
3. **Is input closed or half-open?**
4. **Has it been normalized to [l,r) at the API boundary?**
5. **Are 0..n−1 distinguished from 0..n?**
6. **Is n=0 handled validly?**
7. **Do [l,l) and [n,n) have explicit contracts?**
8. **Is a single element [i,i+1) visited exactly once?**
9. **Does the loop use `i<right` with a termination proof?**
10. **When shifting windows, do add/remove use the right indices?**
11. **Does closed-interval conversion validate before `r+1`?**
12. **Does binary search have an invariant and shrink the interval every step?**
13. **Does midpoint avoid intermediate `int` overflow?**
14. **Is insertion point n of lower/upper bound accepted?**
15. **Do prefix and difference arrays allocate a slot for boundary n?**
16. **Does segment tree use `--right` before reading exclusive right?**
17. **Does divide-and-conquer produce two non-overlapping subranges smaller than the parent?**
18. **Do rectangles use half-open intervals in both dimensions?**
19. **Are Java API endpoint contracts followed accurately?**
20. **Do strings use UTF-16 or code points/graphemes?**
21. **Do workers/chunks have non-overlapping write regions?**
22. **Does pagination require k>0 and advance toward n?**
23. **Do sum types avoid overflow on expected inputs?**
24. **Do empty aggregates like min/average have explicit contracts?**
25. **Have algorithms been checked against direct oracles?**
26. **Have empty/full/singleton/invalid ranges been tested?**
27. **Do copies/snapshots leave the input intact?**
28. **Do parameter names and comments explicitly document exclusive endpoints?**

## 33. Conclusion

**A half-open interval [l,r)** is a **consistent contract covering element count, boundary positions, termination conditions, and work partitioning**, not merely a notational preference. It gives length=r−l, range queries P[r]−P[l], splits [l,m)+[m,r), insertion point n in binary search, and unambiguous window operations add(--L), add(R++), remove(L++), and remove(--R).

The key to reducing off-by-one bugs is not just choosing [l,r), but **enforcing the convention consistently from input through all internal helpers, validating before converting indices, proving loop invariants and progress, and testing empty/full/singleton boundaries against independent oracles**. Once these rules become habit, implementing and reviewing Java algorithms becomes substantially more reliable.
