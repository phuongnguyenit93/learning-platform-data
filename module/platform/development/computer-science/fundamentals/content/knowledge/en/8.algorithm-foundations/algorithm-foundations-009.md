# Sorting, Comparison Ordering, and the Meaning of Stability

When a learning platform displays submissions ordered by **score from highest to lowest**, two seemingly simple yet distinct questions arise: "Which submission must come before which?" and "If two submissions have the same score, must their previous relative order be preserved?" The first relates to **ordering relations and comparison rules**; the second relates to **stability of a sorting algorithm**.

A program can sort "accurately by score" yet still create a confusing experience if tied records keep swapping positions. Worse, a comparator with contradictory rules can make results unpredictable or violate assumptions of a sorting library. Understanding sorting from **specification, mathematical, and algorithmic** perspectives helps avoid these defects.

This lesson belongs to the **Algorithm Foundations** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Its content connects computational thinking, data representation, logic, and complexity with real-world scenarios: learner rankings, log sorting, database queries, large-data processing, and memory optimization.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **sort keys**, **comparison rules**, **ascending/descending order**, and **lexicographic order**.
2. Explain properties required of an ordering relation and consequences when a comparator is inconsistent.
3. Define **stable sort** precisely and identify what is preserved when two elements share equal keys.
4. Trace representative algorithms such as insertion sort and merge sort, understanding why some algorithms can be stable or unstable.
5. Compare time, space, and trade-offs across insertion sort, merge sort, quicksort, heapsort, and other sorting approaches.
6. Implement multi-criteria sorting in Python using composite keys or multiple stable passes.
7. State how to achieve **deterministic** ordering when querying databases and recognize limitations of `ORDER BY`.
8. Test three core properties: **no lost records**, **sorted order**, and **preserving order of equal-key elements if stability is required**.

## 2. What Is the Sorting Problem?

**Sorting** transforms a sequence of elements into an ordered sequence according to a specified rule.

Suppose the input is:

\[
A=[a_0,a_1,\ldots,a_{n-1}].
\]

We seek a permutation:

\[
B=[a_{\pi(0)},a_{\pi(1)},\ldots,a_{\pi(n-1)}]
\]

such that:

1. **No elements lost or added:** `B` contains the exact elements of `A`, including multiplicities.
2. **Ordered:** For every pair of adjacent positions, the preceding element does not belong after the following element under the chosen rule.

When sorting **ascending** by numeric key \(k\), the condition is:

\[
k(B_i)\le k(B_{i+1})\quad\text{for all }0\le i<n-1.
\]

When sorting **descending**, replace with \(\ge\).

For multi-field records, we must also answer: compare the whole record, or only certain fields? If two records have equal values on the compared fields, what does the system do?

### 2.1. Distinguishing Records and Sort Keys

Consider a list of submissions received in initial order:

| Original Position | Submission ID | Score | Submitted At |
| ---: | --- | ---: | --- |
| 0 | A | 8 | 09:01 |
| 1 | B | 9 | 09:02 |
| 2 | C | 8 | 09:03 |
| 3 | D | 8 | 09:04 |
| 4 | E | 9 | 09:05 |

If sorting **only by score descending**, submissions B and E share key 9, while A, C, and D share key 8. Their submission IDs differ, yet their **keys are equal**. Sorting need not distinguish them without a secondary criterion.

One valid descending-score sorted result is:

~~~text
B(9), E(9), A(8), C(8), D(8)
~~~

Another result also valid **under descending score** is:

~~~text
E(9), B(9), D(8), A(8), C(8)
~~~

Both sequences satisfy the score condition, yet only the first preserves the relative order of **tied-score** submissions from the input.

## 3. Ordering Relations and Comparison Rules

A sorting algorithm must have a way to decide which element **comes before**, **comes after**, or **is considered tied with respect to the sorting criterion**.

### 3.1. Keys and Comparators

Two common ways to specify ordering:

- **Key function:** \(k(x)\) extracts a comparable value from record `x`, such as **score**, **timestamp**, or tuple **(score, code)**.
- **Comparator function:** \(\operatorname{cmp}(a,b)\) determines whether `a` comes before, ties with, or comes after `b`; libraries typically represent this as negative, 0, or positive.

Python example:

~~~python
bai_lam = [
    {"id": "A", "diem": 8},
    {"id": "B", "diem": 9},
    {"id": "C", "diem": 8},
]

ket_qua = sorted(bai_lam, key=lambda x: x["diem"], reverse=True)
print([x["id"] for x in ket_qua])  # ['B', 'A', 'C']
~~~

Here **key** returns the score. Submissions A and C are considered **equal by key**, even though they are distinct objects.

### 3.2. Properties Making an Ordering Consistent

For the "precedes or equals" relation denoted \(\preceq\), a **total order** on values requires:

- **Reflexivity:** \(a\preceq a\).
- **Antisymmetry:** if \(a\preceq b\) and \(b\preceq a\), then \(a=b\) in the set considered.
- **Transitivity:** if \(a\preceq b\) and \(b\preceq c\), then \(a\preceq c\).
- **Total comparability:** for any `a, b`, either \(a\preceq b\) or \(b\preceq a\).

In practice, **two distinct records** can share the same key. When sorting by key, we usually have a **total order on key values**, yet on records it may only be a **total preorder**: two distinct records are treated as tied in rank because they share a key.

Another common convention in sorting APIs uses **"strictly precedes"**, denoted \(a\prec b\). Many libraries require properties akin to **strict weak ordering**, namely:

1. No element strictly precedes itself.
2. If `a` precedes `b`, then `b` does not precede `a`.
3. The "precedes" relation is transitive.
4. The "incomparable / tied" relation (where **neither precedes the other**) must also be consistent and transitive.

Exact comparator contract details depend on language and library. The common requirement: **comparison rules must never contradict themselves**.

### 3.3. How Can a Comparator Be Wrong?

Consider an invalid rule:

~~~text
A precedes B
B precedes C
C precedes A
~~~

These three statements form a **cycle**. No linear ordering can satisfy all three simultaneously. Passing such a comparator to a sorting algorithm may yield results depending on how the algorithm invokes the comparator, or violate library contracts.

Another bug is using **a ≤ b** to answer "does `a` strictly precede `b`?". When `a = b`, both \(a\le b\) and \(b\le a\) hold, violating the strict-precedence requirement. Many APIs require **a < b** rather than **a ≤ b**.

### 3.4. Distinguishing "Equal" in Three Senses

| Question | Example: A and C Both Score 8 | Conclusion |
| --- | --- | --- |
| Are the two records the same object? | ID A differs from ID C | No |
| Do the two records have the same sort key? | 8 = 8 | Yes |
| Are the two records equal in all fields? | IDs differ | No |

Sorting **stability** concerns the second row: **equality under the sorting rule**, without requiring the two objects or their entire contents to be identical.

## 4. Stability of Sorting

### 4.1. Formal Definition

A sorting algorithm is **stable** if for any two elements \(a_i\), \(a_j\) in the input:

\[
i<j\quad\text{and}\quad k(a_i)=k(a_j)
\]

implies that in the output, \(a_i\) **still appears before** \(a_j\).

In other words, **a stable sort preserves the relative order of elements with equal keys**.

Returning to the score data:

~~~text
Input:            A(8), B(9), C(8), D(8), E(9)
Stable sort:      B(9), E(9), A(8), C(8), D(8)
Potentially
unstable sort:    E(9), B(9), D(8), A(8), C(8)
~~~

The second result merely **illustrates a valid ordering that does not preserve stability**, not a claim that every unstable algorithm produces that exact sequence.

### 4.2. What Does Stability Protect?

Stability is particularly useful when:

- **Prior order carries meaning:** tied-score submissions preserve earlier/later submission order.
- **Already sorted by a secondary criterion:** a stable sort on the primary criterion preserves the secondary-criterion order.
- **UI tables:** users switch filters or primary columns without wanting tied rows to shuffle arbitrarily.
- **Log processing:** when records with the same timestamp arrive in read order, a stable sort preserves that order within each key group.

However, **stability does not by itself define a unique order** if the input order is nondeterministic. If data is read from a database without `ORDER BY`, initial order **is not guaranteed**. A stable algorithm only preserves an existing input order; it does not manufacture proper business ordering from data lacking criteria.

### 4.3. Stability Differs from Determinism

- **Stable:** preserves relative order of equal-key elements **relative to input**.
- **Deterministic:** same data, configuration, and specified conditions yield the same result.
- **Total order with tie-breaker:** compares an additional secondary key such as a unique ID to fix ordering among records tied on the primary key.

An unstable algorithm can still produce deterministic output on a given input. Conversely, a stable algorithm can produce different outputs when **input order differs**.

## 5. Ascending, Descending, Lexicographic, and Multi-Key Ordering

### 5.1. Ascending and Descending

For numeric keys, two familiar directions:

- **Ascending:** 1, 2, 3, 4.
- **Descending:** 4, 3, 2, 1.

For text, **how strings are compared** must be defined: by raw bytes, Unicode code points, case sensitivity, or language **collation**. "Sort alphabetically" is not a complete specification for multilingual systems.

For dates and times, format and time zone must be specified. Comparing date strings naively can fail if formats are unnormalized or records span different time zones.

### 5.2. Lexicographic Order

For tuple keys:

\[
k(x)=(k_1(x),k_2(x),\ldots,k_m(x)),
\]

we compare at the **first differing component**. The first component has the highest priority.

Example key **(score descending, submission time ascending)**:

- Score 9 precedes score 8.
- If scores match, time 09:02 precedes 09:05.

In Python, tuples compare lexicographically, so **(-score, time)** can be used when score is numeric and needs descending order:

~~~python
bai_lam = [
    {"id": "A", "diem": 8, "gio": "09:01"},
    {"id": "B", "diem": 9, "gio": "09:02"},
    {"id": "C", "diem": 8, "gio": "09:03"},
    {"id": "D", "diem": 8, "gio": "09:04"},
    {"id": "E", "diem": 9, "gio": "09:05"},
]

ket_qua = sorted(
    bai_lam,
    key=lambda x: (-x["diem"], x["gio"]),
)
print([x["id"] for x in ket_qua])
# ['B', 'E', 'A', 'C', 'D']
~~~

Time strings formatted as **HH:MM** in the example share the same day and are zero-padded, so lexicographic comparison works. In real systems, store timestamps using timezone-aware datetime types and explicit comparison rules rather than assuming string representations always compare correctly.

### 5.3. Tie-Breakers and Unique Keys

Suppose two submissions share both score **and** submission timestamp. If ordering must remain unchanged across queries, a **unique ID** can be appended at the end of the key:

~~~python
key=lambda x: (-x["diem"], x["gio"], x["id"])
~~~

Then any two distinct IDs can be separated by the final key, provided IDs are truly unique and have a valid comparison rule. Stability then barely affects output order since almost no two records share the composite key.

**Trade-off:** adding ID as a secondary criterion may differ from expecting "tied-score records preserve input order." Choose based on specification rather than adding secondary keys arbitrarily.

## 6. Multi-Pass Sorting and Why Stability Matters

Suppose an enrollment table must be sorted by:

1. **Class** ascending — **primary** criterion.
2. **Score** descending — **secondary** criterion.
3. **Original submission order** — used only when both class and score match.

Two implementation approaches:

**Approach 1 — Composite key:** sort in one pass by **(class, -score)** using a stable algorithm to preserve original order when both fields match.

**Approach 2 — Multiple stable passes:** sort by the **secondary criterion first**, then stably sort by the **primary criterion**. The later pass must be stable to preserve the previous pass's result inside each primary-key group.

~~~python
records = [
    {"id": "A", "lop": "B", "diem": 8},
    {"id": "B", "lop": "A", "diem": 9},
    {"id": "C", "lop": "B", "diem": 8},
    {"id": "D", "lop": "A", "diem": 8},
    {"id": "E", "lop": "B", "diem": 9},
]

# SECONDARY criterion first: score descending.
records = sorted(records, key=lambda x: x["diem"], reverse=True)

# PRIMARY criterion second: class ascending.
# Python's sorted is stable, preserving score order within each class.
records = sorted(records, key=lambda x: x["lop"])

print([x["id"] for x in records])
# ['B', 'D', 'E', 'A', 'C']
~~~

Result:

- Class **A**: B(9), D(8).
- Class **B**: E(9), A(8), C(8).
- Submissions A and C, both in class B with score 8, preserve original order A before C.

If the **class-sorting pass were unstable**, it could scramble items within the same class, destroying the score priority from the first pass.

**Rule to remember:** when stably sorting by multiple keys across multiple passes, **sort from least-significant key to most-significant key**.

## 7. Stable and Unstable Sorting Algorithms

Stability is a **property of an implementation**, not solely of an algorithm's name. An algorithm commonly implemented unstably can sometimes be modified to become stable, at the cost of extra memory or structural changes.

| Algorithm (common implementation) | Best Time | Average | Worst | Typical Auxiliary Space | Stable? |
| --- | --- | --- | --- | --- | --- |
| **Insertion sort** | O(n) | O(n²) | O(n²) | O(1) | Yes |
| **Bubble sort** with early stop | O(n) | O(n²) | O(n²) | O(1) | Yes, if swapping only when strictly out of order |
| **Selection sort** swapping two positions directly | O(n²) | O(n²) | O(n²) | O(1) | Usually no |
| **Array merge sort** | O(n log n) | O(n log n) | O(n log n) | O(n) | Yes if merging takes left element on ties |
| **Common in-place quicksort** | O(n log n) | O(n log n) expected with proper partition | O(n²) | O(log n) avg for recursion; O(n) worst | Usually no |
| **Array heapsort** | O(n log n) | O(n log n) | O(n log n) | O(1) | Usually no |
| **Timsort** | O(n) | O(n log n) | O(n log n) | Up to O(n) | Yes |

**Notes on the table:**

- "`O(1)` auxiliary space" excludes the input array; "`O(n)` auxiliary space" typically accounts for buffers or intermediate copies.
- For quicksort, complexity depends on pivot choice and partitioning; poor pivot selection can cause `O(n²)`. `O(log n)` call stack describes typical near-balanced partitioning.
- Timsort is the stable algorithm used by **`sorted`** and **`list.sort`** in Python; it exploits already-ordered runs in the data.
- Do not choose an algorithm solely on Big-O. Input data, RAM limits, stability, memory access patterns, runtime environment, and maintainability all matter.

### 7.1. Three Questions Before Choosing an Algorithm

1. **How many elements are there, and how much is already partially sorted?**
2. **Must elements with equal keys preserve their original order?**
3. **What constraints exist on memory, latency, and how data is stored/accessed?**

For small or nearly sorted lists, insertion sort can be simple and effective. For large in-memory datasets, `O(n log n)` algorithms are usually better suited. When data does not fit in RAM, **external sorting** strategies are needed.

## 8. Insertion Sort: Why Is It Stable?

**Insertion sort** scans left to right and inserts each element into its proper place in the **already-sorted prefix**.

For ascending sort, when placing a new element `x`, the algorithm shifts right those elements with keys **strictly greater than** `x`. Crucially, **it does not shift elements with keys equal to `x`**; thus the new element is placed **after** equal-key elements that preceded it.

### 8.1. Trace with ID-Tagged Records

Input in order:

~~~text
A(3), B(1), C(3), D(2)
~~~

Steps:

| Step | Element to Insert | Sorted Prefix After Step |
| ---: | --- | --- |
| Init | A(3) | A(3) |
| 1 | B(1) | B(1), A(3) |
| 2 | C(3) | B(1), A(3), C(3) |
| 3 | D(2) | B(1), D(2), A(3), C(3) |

Records A and C sharing key 3 preserve their order **A before C**.

### 8.2. Python Code

~~~python
def insertion_sort_stable(items):
    """Sort ascending by 'diem', preserving order of equal keys."""
    a = items[:]  # Copy to avoid mutating input list.

    for i in range(1, len(a)):
        x = a[i]
        j = i - 1

        # Shift only elements STRICTLY GREATER than x, not equal keys.
        while j >= 0 and a[j]["diem"] > x["diem"]:
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = x

    return a


mau = [
    {"id": "A", "diem": 3},
    {"id": "B", "diem": 1},
    {"id": "C", "diem": 3},
    {"id": "D", "diem": 2},
]
print([x["id"] for x in insertion_sort_stable(mau)])
# ['B', 'D', 'A', 'C']
~~~

The crux lies in the condition **`>`**, not **`>=`**. Replacing it with `>=` would let a later element jump ahead of an equal-key element, breaking stability.

### 8.3. Loop Invariant and Correctness

Before iteration `i`, slice **`a[0:i]`** is already sorted and preserves the relative order of equal-key elements processed so far. The inner loop shifts elements with keys strictly greater than `x`, then places `x` immediately after elements with keys no larger than `x`. Hence:

- Slice `a[0:i+1]` is sorted.
- No elements are lost or fabricated.
- Elements with equal keys retain their arrival order.

When `i` reaches `n`, the entire list is sorted and stable.

### 8.4. Complexity

- If the list is already ascending, **`a[j] > x`** fails almost immediately: **O(n)** time.
- If the list is descending, each element must shift across the entire preceding prefix: step count proportional to \(1+2+\cdots+(n-1)=n(n-1)/2\), hence **O(n²)**.
- The code creates a copy **`a = items[:]`**, thus using **O(n)** auxiliary space for the function overall, even though in-place insertion sort uses only **O(1)** auxiliary space.

That final distinction is vital: **complexity of the core algorithm** and **complexity of a concrete code implementation** can differ due to input copying.

## 9. Merge Sort: Preserving Stability During Merge

**Merge sort** uses divide and conquer:

1. Split the sequence into two halves.
2. Sort each half.
3. **Merge** the two sorted sequences into one combined sequence.

To preserve stability, when the front keys of both halves **are equal**, pick the element from the **left half** first. Because in the original input any element in the left half appeared before any equal-key element in the right half, this choice protects original order.

### 9.1. Merge Example

Two ascending halves:

~~~text
Left:   A(2), C(5)
Right:  B(2), D(4)
~~~

Stable merge:

~~~text
A(2), B(2), D(4), C(5)
~~~

At the first step, A(2) and B(2) share key 2; we take A first because A sits in the left half. Had the algorithm picked **the right side on ties**, it would reverse A and B.

### 9.2. Python Code

~~~python
def merge_sort_stable(items):
    if len(items) <= 1:
        return items[:]

    mid = len(items) // 2
    left = merge_sort_stable(items[:mid])
    right = merge_sort_stable(items[mid:])

    merged = []
    i = j = 0

    while i < len(left) and j < len(right):
        # Take left on equal keys => preserves stability.
        if left[i]["diem"] <= right[j]["diem"]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


mau = [
    {"id": "A", "diem": 2},
    {"id": "B", "diem": 2},
    {"id": "C", "diem": 1},
]
print([x["id"] for x in merge_sort_stable(mau)])
# ['C', 'A', 'B']
~~~

**A and B** both have score 2, and A stays before B. In this implementation, slicing and creating intermediate lists also consume memory. For standard array-based merge sort, peak auxiliary space is roughly **O(n)**, and time is **O(n log n)**.

### 9.3. Why O(n log n)?

At each split level, total elements processed during merging is `O(n)`. The number of levels is roughly **\(\log_2 n\)**. Thus:

\[
T(n)=2T(n/2)+O(n)=O(n\log n).
\]

This complexity applies across best, average, and worst inputs for standard merge sort. However, data-movement and buffer-allocation costs can make real-world runtime differ from other algorithms on small inputs.

## 10. Why Are Selection Sort and Heapsort Usually Unstable?

### 10.1. Swap-Based Selection Sort Can Break Equal-Key Order

A familiar selection sort finds the minimum in the unsorted suffix and **swaps** it with the first element of that suffix.

Example:

~~~text
Initial:    A(2), B(2), C(1)
Pick min:   C(1) at end
Swap:       C(1), B(2), A(2)
~~~

Elements A and B sharing key 2 got reversed: **A before B** became **B before A**. The sequence is still accurately sorted by score, yet **not stable**.

Selection sort can be implemented stably by taking the minimum and **shifting** intervening elements instead of swapping directly; in exchange, many element shifts are required. Thus one should not claim "no algorithm named selection sort can ever be stable."

### 10.2. Heapsort

Heapsort uses a **heap**, a structure supporting priority access to the largest or smallest element. In standard in-place heapsort, repeated swaps between the heap root and the end of the unsorted region can change the relative order of equal-key elements.

The algorithm takes **O(n log n)** time and **O(1)** auxiliary space in typical array implementations, yet is **unstable** without extra tie-handling mechanisms.

### 10.3. Quicksort

Quicksort partitions elements around a **pivot**, then recurses on the parts. Many in-place partitioning schemes reorder elements and do not preserve relative order of equal-key items, so they are typically **unstable**.

Quicksort can be very fast in memory on suitable data, yet:

- Performance depends on pivot selection and partitioning.
- Worst case can reach `O(n²)`.
- If equal-key order must be preserved, choose a **stable variant** or use another algorithm with an explicit stability contract.

## 11. Stability Is Not Free, Yet Not Always More Expensive

Two points should be kept distinct:

1. A stable sort **does not have to be slower** than an unstable sort. Insertion sort and merge sort are naturally stable by how they handle equal keys; Timsort is both stable and high-performing on real-world data.
2. Turning an unstable algorithm into a stable one may require **extra memory**, **recording original indices**, or **altering the partitioning mechanism**.

### 11.1. Decorating Keys with Input Index

One way to make ordering explicit is to add **original position** as a secondary key:

\[
k'(a_i)=(k(a_i),i).
\]

When \(k(a_i)=k(a_j)\) and \(i<j\), index `i` dictates that element \(a_i\) must precede \(a_j\).

Example:

~~~python
du_lieu = [
    {"id": "A", "diem": 3},
    {"id": "B", "diem": 1},
    {"id": "C", "diem": 3},
]

da_gan_vi_tri = [
    (record["diem"], vi_tri, record)
    for vi_tri, record in enumerate(du_lieu)
]

da_gan_vi_tri.sort(key=lambda x: (x[0], x[1]))

ket_qua = [record for _, _, record in da_gan_vi_tri]
print([x["id"] for x in ket_qua])  # ['B', 'A', 'C']
~~~

With key pair **(score, original index)**, an element with the same score that appeared earlier has a smaller key. This method uses **O(n)** extra space to store tuples or pairs, yet makes tie-breaking explicit even if the underlying sort offers no stability guarantee.

Note: **original index ties to the current input order**, not business timestamps. If input came from an unordered query, original index does not yield a durable business order.

## 12. Comparators Must Be Consistent and Safe on Real Data

### 12.1. Do Not Use Arbitrary Subtraction in Comparators

In some languages or libraries, a comparator must return negative / 0 / positive. Writing:

~~~text
compare(a, b) = a.score - b.score
~~~

can cause **integer overflow** if numeric types are bounded and the difference exceeds representable range; the sign of the result may flip. Use the language's numeric comparison helpers or explicit relational comparisons instead.

In Python one can write a comparator as below, though **key** is usually clearer and less error-prone:

~~~python
from functools import cmp_to_key

def cmp_diem_tang(a, b):
    return (a["diem"] > b["diem"]) - (a["diem"] < b["diem"])

du_lieu = [
    {"id": "A", "diem": 8},
    {"id": "B", "diem": 7},
    {"id": "C", "diem": 8},
]

ket_qua = sorted(du_lieu, key=cmp_to_key(cmp_diem_tang))
print([x["id"] for x in ket_qua])  # ['B', 'A', 'C']
~~~

The comparator above assumes **scores are normal comparable numbers**. For data with `NaN` or incompatible types, explicit rules must be defined.

### 12.2. Missing Values and `NaN`

Suppose a submission **has no score yet**. If in Python the score field is **`None`**, comparing an integer with `None` is invalid. **`NaN`** (*Not a Number*) also deserves attention: `<`, `>`, and `==` comparisons involving `NaN` violate total-order intuition.

Never silently treat missing scores as 0, because **"ungraded" differs from "scored 0."**

The specification can choose one of these policies:

- Records without scores go **last**.
- Records without scores go **first**.
- Exclude from ranking list while keeping in a pending list.
- Reject invalid data before sorting.

Example: **scored first, score descending, unscored last**:

~~~python
import math

def khoa_diem(record):
    diem = record["diem"]
    if diem is None:
        return (1, 0)  # Unscored group goes last.
    if isinstance(diem, bool) or not isinstance(diem, (int, float)):
        raise ValueError("Score must be a number or None")
    if not math.isfinite(diem):
        raise ValueError("Score must be finite")
    return (0, -diem)  # Scored group, score descending.

du_lieu = [
    {"id": "A", "diem": None},
    {"id": "B", "diem": 0},
    {"id": "C", "diem": 9},
    {"id": "D", "diem": None},
]

ket_qua = sorted(du_lieu, key=khoa_diem)
print([x["id"] for x in ket_qua])
# ['C', 'B', 'A', 'D']
~~~

A and D are both unscored, sharing key **(1,0)**, so Python keeps A before D via stability. Never use conflicting "missing data" rules across layers—such as application placing `NULL` last while DB query places `NULL` first—if consistent ordering everywhere is required.

### 12.3. Text and Collation Rules

Sorting Vietnamese strings is not just comparing raw characters. One must specify:

- Case-sensitive or case-insensitive?
- Distinguish accents/diacritics and tone marks?
- Use language-specific **locale** collation order?
- If two strings tie under collation, preserve original order or add a secondary key?
- Normalize Unicode before processing?

For example, two strings can render identically yet be encoded by different Unicode code-point sequences. Unicode normalization or proper collation aligns results with user expectations, yet the exact comparison rule must still be documented in the specification.

## 13. Comparison-Based Sorting and the `O(n log n)` Bound

### 13.1. Lower Bound for Comparison Sorting

Suppose there are **`n` distinct elements**, and the algorithm gathers ordering information solely by querying pairwise comparisons. There are \(n!\) possible input permutations.

A binary decision tree with **`h` comparisons** on its longest path can distinguish at most \(2^h\) outcomes. To distinguish all permutations:

\[
2^h\ge n!\quad\Longrightarrow\quad h\ge\log_2(n!).
\]

By factorial growth approximation:

\[
\log_2(n!)=\Theta(n\log n).
\]

Therefore, **every general comparison-only sorting algorithm** has a lower bound of **\(\Omega(n\log n)\)** comparisons in the worst case. This is why merge sort, heapsort, and optimal comparison sorts achieving **O(n log n)** worst-case are notable.

This lower bound applies to the **comparison-sorting model** under the stated assumptions; it does not mean every specific sorting problem must take `n log n`.

### 13.2. When Can Sorting Be Faster?

If keys have special structure, algorithms not relying solely on pairwise comparisons can be used:

- **Counting sort:** counts frequencies of integer keys in a small range. Can achieve **O(n + K)** time and auxiliary space related to `n, K`, where `K` is the number of possible key values; has a stable version when distributing by cumulative counts properly.
- **Radix sort:** processes key digits/positions sequentially. With `d` digits and `O(n + K)` per pass, total is **O(d(n + K))**. When sorting from least-significant digit to most-significant digit (**LSD radix sort**), passes generally must be **stable** to preserve previous passes' ordering.
- **Bucket sort:** distributes into buckets and sorts inside each bucket; performance depends on input distribution and within-bucket sorting.

These methods do not break the general comparison lower bound because they **exploit additional assumptions about key domain and data representation**.

### 13.3. Why Is Stability Crucial in Radix Sort?

Suppose sorting two-digit integers in two passes:

1. By the **units digit**.
2. By the **tens digit**.

If the second pass is stable, among numbers sharing the same tens digit, units-digit ordering from the first pass is preserved, so the final result is ascending in both digits.

If the second pass is unstable, it can scramble order inside a tens-digit group, breaking the first pass's work. This is precisely the **"secondary key first, primary key second"** principle from Section 6.

## 14. Memory, Data Access, and Practical Trade-offs

Big-O is an important tool yet does not capture every cost of real hardware.

### 14.1. In-Place Algorithms and Auxiliary Space

- **In-place:** typically uses only a small amount of extra memory relative to `n` to sort directly in the input structure; exact definition should be stated per context.
- **Out-of-place:** allocates extra buffers, lists, or auxiliary structures to produce output.

For example, array merge sort typically needs `O(n)` auxiliary space, while array heapsort can use `O(1)` auxiliary space. Yet merge sort can be **stable and easy to combine when handling out-of-RAM data**, so memory savings must be balanced against other criteria.

### 14.2. CPU Cache Effects

On real hardware:

- Contiguously stored data achieves better **cache locality** than scattered pointer accesses.
- Memory allocations and record moves can heavily impact latency.
- Comparing long strings can be far more expensive than comparing integers.
- If computing keys requires lookups or complex work, the cost of the **key function** must be counted separately.

Thus, two `O(n log n)` algorithms can still exhibit different actual runtimes on the same data.

### 14.3. External Merge Sort

If data is too large to fit in RAM, a common strategy is:

1. Read chunks of data that fit in memory.
2. Sort each chunk into sorted **runs**.
3. Write runs to storage.
4. **Merge multiple runs** to produce the final sorted sequence.

If stability is required **across the entire original data stream**, equal-key order must be preserved when merging runs—for instance, by tagging original indices or prioritizing runs/elements so initial order is never inverted.

When evaluating external sort, **disk read/write** costs, buffer sizes, and merge pass counts can outweigh in-RAM comparison counts. In distributed systems, **network transfer** costs and out-of-order partition arrivals also come into play.

## 15. Sorting in Python: Correct and Maintainable

### 15.1. `sorted` and `list.sort`

Python offers two standard methods:

- **`sorted(iterable, key=..., reverse=...)`** returns a new sorted list without mutating the input container.
- **`list.sort(key=..., reverse=...)`** sorts an existing list in place and returns **`None`**.

Both are **stable** under Python's contract.

~~~python
x = [4, 1, 3]
y = sorted(x)

print(x)  # [4, 1, 3]
print(y)  # [1, 3, 4]

ket_qua = x.sort()
print(x)         # [1, 3, 4]
print(ket_qua)   # None
~~~

### 15.2. Prefer `key` Over Comparator Whenever Possible

A **`key`** function clarifies "which value is used for sorting." It is typically easier to test than a multi-branch comparator and avoids non-transitivity.

Example sorting submissions by score descending, name ascending, and ID ascending:

~~~python
records = [
    {"id": "u02", "ten": "Lan", "diem": 8},
    {"id": "u01", "ten": "An", "diem": 9},
    {"id": "u03", "ten": "Binh", "diem": 9},
]

records_sorted = sorted(
    records,
    key=lambda r: (-r["diem"], r["ten"], r["id"]),
)
print([r["id"] for r in records_sorted])
# ['u01', 'u03', 'u02']
~~~

In Vietnamese applications, sorting names requires an appropriate collation rule if natural-language order is desired. Python string comparison here uses Unicode code-point order, which **is not automatically** Vietnamese alphabetical order.

### 15.3. Does `reverse=True` Break Stability?

**No.** Python guarantees stable sorting even with **`reverse=True`**. Two elements with equal keys preserve their original relative order.

However, creating negated keys like **`-score`** only works for **numeric keys**. A minus sign cannot be applied directly to strings or datetimes. For multiple fields with mixed ascending/descending directions, use multiple stable passes or build an appropriate key/comparison wrapper.

## 16. Sorting in SQL: Algorithm Stability Is Not a Query Guarantee

Relational databases store and process **sets/multisets of rows**. Never treat physical record order as query output order.

Example:

~~~sql
SELECT submission_id, student_id, score, submitted_at
FROM submissions
ORDER BY score DESC;
~~~

The query requests **descending score**, yet rows with equal scores may appear in different orders across executions or query plans. SQL **does not implicitly promise to preserve insertion order** for records tied on the `ORDER BY` key.

### 16.1. For Explicit Ordering, Add Secondary Keys

If we need **score descending**, then **submitted time ascending**, finally **ID ascending**:

~~~sql
SELECT submission_id, student_id, score, submitted_at
FROM submissions
ORDER BY
    score DESC,
    submitted_at ASC,
    submission_id ASC;
~~~

If **`submission_id`** is unique and all values follow `NULL`/collation policies, this key tuple can produce a deterministic ordering across distinct rows.

**Do not equate that with "SQL uses a stable sorting algorithm"**: that is determinism from a sufficiently detailed `ORDER BY` specification, not from the database's internal sorting algorithm.

### 16.2. `NULL`, Collation, Indexes, and Pagination

- Ordering of **`NULL`** in `ORDER BY` can vary across DBMSs and configurations; specify explicit policy and syntax matching the database used.
- **Collation** determines string comparison order, case sensitivity, diacritics, and locale rules.
- An **Index** can help avoid expensive sorts for certain queries, yet not every `ORDER BY` is fully satisfied by an index.
- When **paginating** with `LIMIT/OFFSET`, sufficiently detailed ordering is needed to prevent tied rows from shifting positions across queries.
- If data mutates between page loads, even `ORDER BY` with a unique key does not by itself guarantee pages come from **the same data snapshot**. Snapshot/transactions or keyset pagination suited to the problem may be needed.

This illustrates how a simple algorithmic idea connects with **storage**, **transactions**, **networking**, and **user experience**.

## 17. Sorting Logs and Distributed Data

Suppose logs have these fields:

~~~json
{
  "event_id": "evt-104",
  "service": "enrollment",
  "timestamp_utc": "2026-11-29T09:00:00Z",
  "sequence": 104
}
~~~

The goal may be displaying events chronologically. Yet two events with the same timestamp **did not necessarily occur simultaneously**:

- Clocks have finite resolution.
- Different servers may not have perfectly synchronized clocks.
- Network packets may arrive delayed or out of order.
- Multi-threaded logging can interleave.

If **`sequence`** ordering is defined and reliable within a single service, key **(timestamp_utc, service, sequence)** can yield a reproducible order. However, if `sequence` increments only **per server**, one cannot deduce a global causal ordering across servers.

**Sorting by timestamp does not automatically prove causality.** Reconstructing "which event causally preceded another" in distributed systems requires additional models and data such as message send/receive relations and logical clocks.

## 18. When Is Full Sorting Unnecessary?

Sometimes the problem only needs:

- **Largest/smallest element:** a single pass achieves `O(n)` time and `O(1)` auxiliary space.
- **Top `k` largest elements:** a heap of size `k` achieves `O(n log k)` time and `O(k)` space, for \(1\le k\le n\).
- **A rank threshold:** an appropriate selection algorithm can be used instead of sorting everything.
- **Maintaining a sorted list:** if continuously inserting items, pick a data structure supporting efficient updates/queries rather than re-sorting everything every time.

For **top-k**, decide clearly how to handle **tied elements at rank `k`**. One can return exactly `k` elements by tie-breaker, or return all tied elements. Those two policies produce different result counts.

For **infinite data streams**, one cannot wait to collect everything and sort a finite list. Systems typically process over **time windows**, **running top-k**, or another bounded criterion.

## 19. Testing Correctness of Sorting Algorithms

A good test does not merely check "the output looks sorted."

### 19.1. Three Mandatory Properties

**Property 1 — Data preservation:** Output must be a permutation of input, preserving exact multiplicities of every element.

**Property 2 — Sortedness:** For every adjacent pair, keys do not violate the chosen sort direction.

**Property 3 — Stability (if required):** Within every equal-key group, ID order must match original order.

These three properties are independent: an algorithm can produce an ascending sequence while **dropping records**, or keep all records in sorted order while **reordering tied-key items**.

### 19.2. Python Testing Example

~~~python
def kiem_tra_sap_xep_on_dinh(dau_vao, dau_ra):
    # Assume unique IDs and each element has 'id', 'diem' fields.
    id_vao = [x["id"] for x in dau_vao]
    id_ra = [x["id"] for x in dau_ra]

    # Preserve records (since IDs are unique).
    if set(id_vao) != set(id_ra) or len(id_vao) != len(id_ra):
        return False

    # Correct ascending score order.
    if any(dau_ra[i]["diem"] > dau_ra[i + 1]["diem"]
           for i in range(len(dau_ra) - 1)):
        return False

    # For equal scores, original index must increase.
    vi_tri_goc = {item["id"]: i for i, item in enumerate(dau_vao)}
    for i in range(len(dau_ra) - 1):
        a, b = dau_ra[i], dau_ra[i + 1]
        if a["diem"] == b["diem"]:
            if vi_tri_goc[a["id"]] > vi_tri_goc[b["id"]]:
                return False

    return True


mau = [
    {"id": "A", "diem": 2},
    {"id": "B", "diem": 1},
    {"id": "C", "diem": 2},
]
ket_qua = sorted(mau, key=lambda x: x["diem"])
print(kiem_tra_sap_xep_on_dinh(mau, ket_qua))  # True
~~~

This code illustrates **testing ideas**, assuming unique IDs, immutable data during inspection, and comparable scores. In a shared library, type validation, duplicate-ID handling, and values like `None`/`NaN` (if permitted) must be added.

### 19.3. Recommended Test Cases

| Case | Purpose |
| --- | --- |
| Empty sequence | No out-of-bounds access |
| Single element | Unchanged |
| Already ascending | Check favorable case |
| Fully descending | Check high shift/split count |
| All keys equal | Check stability |
| Interleaved equal keys | Catch order inversion after swaps |
| Negative, 0, large values | Check comparator and key domain |
| Missing data / `NaN` if allowed | Check explicit policy |
| Records sharing key with distinct IDs | Separate key from record |
| Huge data or out-of-RAM storage | Check complexity, space, and operational limits |

**Finite testing does not replace a correctness proof** over all inputs; combining invariant reasoning, complexity analysis, and automated testing is far more reliable.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming "equal score" means "same record" | Misunderstands stability | Separate key from identifier |
| Failing to define a tie-breaker | Table ordering may shift | Define secondary key or require preserving original order |
| Non-transitive comparison | Comparator violates contract | Test cycles, consistency, and appropriate irreflexivity/negation |
| Using **`<=`** in comparator needing "strictly less" | Two equal values both appear to precede each other | Use strict relation matching interface |
| Using **`>=`** when shifting in insertion sort | Inverts equal-key elements | Shift only strictly greater elements to stay stable ascending |
| Merging in merge sort by picking right on tie | Can lose stability | Pick left first if two keys are equal |
| Thinking `reverse=True` breaks Python stability | Misinterprets tied-key output | Rely on Python's stable-sort contract |
| Sorting primary then secondary across stable passes | Can overwrite primary priority | Sort secondary first, primary second |
| Treating `NULL` as 0 | Corrupts ranking meaning | Define missing-data policy |
| Assuming DB order without `ORDER BY` | Business-unstable results | Write explicit `ORDER BY` with full tie-breakers |
| Checking only that output is ascending | Misses dropped records or broken stability | Check permutation and original order of equal keys |
| Always sorting `n` items when only top-k needed | Wastes unnecessary resources | Consider heap or selection algorithm |

## 21. Practice Exercises

### Exercise 1 — Sorting by One Key

Input data:

~~~text
A(7), B(9), C(7), D(8), E(9)
~~~

Write the **stable descending-score** result. Then write a result **valid in score order yet unstable**.

### Exercise 2 — What Does Stability Mean?

A table has three records X, Y, Z sharing key "status = pending." Why can an unstable sort swap their positions? If order must reflect actual creation time, is stable sort alone enough?

### Exercise 3 — Comparator Properties

A comparator states:

~~~text
a before b, b before c, c before a
~~~

Which property does it violate? Can a single list satisfy all three rules?

### Exercise 4 — Insertion Sort

Given:

~~~text
A(4), B(2), C(4), D(1)
~~~

Trace stable ascending insertion sort and explain why A must precede C.

### Exercise 5 — Merge Sort

Two halves sorted ascending by score:

~~~text
Left:   A(1), C(3)
Right:  B(1), D(2)
~~~

What order does a stable merge produce? When two elements tie in score, why pick from the left half?

### Exercise 6 — Multi-Key

Given records:

| ID | Group | Score |
| --- | --- | ---: |
| A | B | 8 |
| B | A | 9 |
| C | B | 8 |
| D | A | 8 |

Sort **group A before group B**, within each group **score descending**, and preserve original order of records tied on both criteria. Write either a composite key or two stable passes.

### Exercise 7 — Space and Time

Explain:

1. Why does insertion sort have `O(n)` best-case time?
2. Why does array merge sort typically need `O(n)` auxiliary space?
3. Does an insertion sort version that copies the input before sorting still use `O(1)` auxiliary space for the **entire function**?

### Exercise 8 — SQL

A query:

~~~sql
SELECT id, score FROM submissions ORDER BY score DESC;
~~~

Can two records with the same score change order across runs? Write a more deterministic ordering when **`id`** is unique.

### Exercise 9 — Missing Data

A list has scores **9, None, 0, 8, None**. Define a policy sorting scores descending with missing values at the end. Distinguish `None` from 0 and explain whether `None` records preserve their original order under a stable sort.

### Exercise 10 — Lower Bound

Why does comparison-based sorting on `n` distinct elements have an \(\Omega(n\log n)\) worst-case lower bound? Why does counting sort on integer keys in a small range not contradict that?

### Exercise 11 — Choosing a Processing Structure

A system receives 10 million records yet needs only the 100 highest-scoring records. State an approach avoiding a full sort. What is its complexity in `n` and `k`, and what must be specified when multiple records tie at the 100th rank?

### Exercise 12 — Designing Tests

Give a small input capable of catching unstable swap-based selection sort. Besides checking ascending keys, what conditions must be verified to confirm a stable sort is implemented correctly?

## 22. Solution Hints

**Exercise 1.** Stable result: **B(9), E(9), D(8), A(7), C(7)**. A score-valid yet unstable result: **E(9), B(9), D(8), C(7), A(7)**.

**Exercise 2.** If the algorithm is unstable, equal-key elements may change order while still satisfying the status ordering. If creation time order is needed, define secondary key **`created_at`** (and potentially unique ID); stable sort alone is insufficient if the input is not already chronologically ordered.

**Exercise 3.** Violates **transitivity** of strict ordering. No linear ordering satisfies the cycle `a → b → c → a`.

**Exercise 4.** After inserting B: **B(2), A(4)**. After C: **B(2), A(4), C(4)**. After D: **D(1), B(2), A(4), C(4)**. C does not pass A because on equal keys, the algorithm does not shift A.

**Exercise 5.** Result: **A(1), B(1), D(2), C(3)**. Picking from the left half on equal keys preserves input order of tied items.

**Exercise 6.** Result: **B(9), D(8), A(8), C(8)**. Composite key can be **`(group, -score)`** with stable sort; or sort score descending first, group ascending second, both passes stable.

**Exercise 7.** (1) Already-ordered sequence means new elements need not shift past many positions. (2) Merging two halves typically uses a buffer holding elements to emit in proper order. (3) **No**: the copy uses `O(n)` space, even though core insertion sort can be in-place.

**Exercise 8.** **Yes**. `ORDER BY score DESC` constrains only score, leaving order of tied records unspecified. One can use **`ORDER BY score DESC, id ASC`** if `id` is unique, per allowed business rules.

**Exercise 9.** Rule: scored group first, missing-score group last; within scored group, descending. Keyed result is **9, 8, 0, None, None**. `None` differs from 0 because an ungraded submission does not mean score 0. Under stable sort, the two `None` records retain their original relative order.

**Exercise 10.** There are `n!` distinct orderings to distinguish; a comparison decision tree needs depth at least `log₂(n!) = Θ(n log n)`. Counting sort uses integer key values as **counting indices**, exploiting key-domain information, so it is not bound by the comparison-only lower bound.

**Exercise 11.** Use a heap of size `k=100`, scanning `n` records in **`O(n log k)`** time and **`O(k)`** auxiliary space. Decide whether to pick exactly 100 using a tie-breaker key, or return all records tied at the 100th threshold.

**Exercise 12.** Example **A(2), B(2), C(1)**: swap-based selection sort swapping A and C can produce **C(1), B(2), A(2)**, inverting A/B. Must test record preservation, sorted key order, and preserving relative order of equal-key items.

## 23. Self-Check List

Before deploying sorting in a program or data system, confirm:

- [ ] **What data** is being sorted: numbers, strings, records, or stateful objects?
- [ ] Are **sort keys** and ascending/descending direction of each key clear?
- [ ] Is the comparator **consistent, transitive**, and compliant with library contracts?
- [ ] How are two **equal-key** elements handled?
- [ ] Is **stability** needed to preserve input order?
- [ ] Is **deterministic ordering** needed via unique tie-breaker keys?
- [ ] Does data contain **`None`, `NULL`, `NaN`**, multilingual strings, or timestamps across time zones?
- [ ] Does the algorithm's complexity suit scale `n`?
- [ ] Have **auxiliary space, allocations, disk access, cache, and networking** been considered?
- [ ] If sorting in multiple passes, do passes run from **secondary key to primary key** using stable sort?
- [ ] If using SQL, is **`ORDER BY`** complete and pagination behavior specified?
- [ ] If only top-k is needed, have you avoided unnecessary full sorting?
- [ ] Have **permutation, sortedness, and stability** plus edge cases been tested?

## 24. Summary

**Sorting** is not merely putting numbers into ascending or descending order. It is the problem of designing a **valid comparison relation**, preserving data, and choosing an algorithm meeting requirements for **ordering, stability, and resource cost**.

A **stable** algorithm preserves the relative order of **equal-key** elements. This property makes multi-criteria sorting easy to compose, retains prior ordering information, and keeps UIs from shifting unexpectedly. However, it **does not automatically create deterministic ordering** if input is unordered or the specification omits tie-breaking rules.

Understanding the relationships among **keys, comparators, Big-O, data structures, memory, databases, and networks** helps pick the right solution: use stable sort to preserve order, composite keys for clear criteria, tie-breakers for reproducible output, and top-k or external sort when data scale makes full in-RAM sorting unsuitable.
