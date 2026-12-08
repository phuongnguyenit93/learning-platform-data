# Searching on Ordered and Unordered Data

Searching is the operation of determining whether a key appears in a dataset, where that key is located, or which records satisfy a condition. For the same question, the right algorithm changes depending on whether **the data is sorted**, **the data is unsorted**, there are multiple queries, or original positions must be preserved.

The two foundational approaches are **linear search** and **binary search**. This lesson also explains options involving hash indexes, ordered search trees, duplicate values, and range queries.

## 1. Formulating the problem before choosing an algorithm

Given a sequence a of n elements and a key x. "Find x" can mean several things:

- **Existence:** return true if at least one element equals x, otherwise false.
- **Find one position:** return an index i such that a[i] = x.
- **First/last position:** when keys repeat, return the smallest/largest index.
- **All positions:** return a list of every i satisfying a[i] = x.
- **Count:** return the number of elements equal to x.
- **Order-based search:** find the first element not less than x, the largest element not exceeding x, or elements within the range [L, R].

We must specify the **indexing convention** (0-based or 1-based), the result when **not found** (−1, null, or an insertion point), how **duplicate keys** are handled, and the comparison relation used.

For example, an unsorted sequence:

~~~text
index:  0  1  2  3  4  5  6
value:  7  2  9  2  5  2  1
~~~

For key x = 2, we have: existence = true; first position = 1; all positions = [1, 3, 5]; occurrence count = 3. If sorted in ascending order into **[1, 2, 2, 2, 5, 7, 9]**, the positions of x in the **new sequence** are [1, 2, 3]. Do not confuse these positions with the indices in the original data.

## 2. Linear search on unordered data

**Linear search** checks each element one after another. For finding the first index:

~~~text
linearFirst(a, x):
    for i from 0 to n-1:
        if a[i] == x:
            return i
    return -1
~~~

No ordering assumptions are needed. If the array is empty, the loop does not execute and returns −1. If multiple equal keys exist, scanning from left to right guarantees returning the **smallest index**.

**Why is it correct?** When the algorithm inspects a[i], every position j < i has already been checked and is not equal to x. If a[i] = x, then i is the first matching position. If the scan finishes without finding it, no element equals x.

Complexity for n elements:

| Case | Number of checks | Cost |
| --- | ---: | --- |
| Key appears right at the start | 1 | O(1) best case |
| Key at the end | n | O(n) |
| Key does not exist | n | O(n) |
| Position broadly distributed | Proportional to n | O(n) average in standard models |
| Storing only the result index | — | O(1) auxiliary space |

If the problem requires **listing all** or **counting exactly** the elements satisfying an arbitrary condition, an O(n) scan is typically needed because any position could contribute to the answer. Outputting k positions also takes O(k) space to store the result list, unless positions are emitted directly one by one.

### When is linear search the right choice?

Linear search is simple and worthwhile when n is small, only a few searches are performed, data changes constantly, the original order must be preserved, or the search condition does not allow eliminating many elements with a single comparison. For example, "find the first student matching three arbitrary conditions" may require inspecting each record if no suitable index exists.

Even when the sequence is already ascending, scanning remains correct; you can **stop early** when encountering a[i] > x, because subsequent elements cannot equal x. However, the worst case is still O(n).

## 3. Why does binary search require ordered data?

Suppose the array is sorted in **ascending order** and accessing a[i] takes O(1). Pick the middle index mid of the search range:

- If a[mid] < x, all elements at mid and to its left cannot equal x; search the right half.
- If a[mid] > x, all elements at mid and to its right cannot equal x; search the left half.
- If a[mid] == x, a matching position is known, though not necessarily the first position if keys repeat.

Each comparison eliminates roughly half of the candidate range. After k iterations, the remaining range length is about n/2^k, so the number of iterations is **O(log₂ n)**. The iterative version needs O(1) auxiliary space; the recursive version needs an extra O(log n) call stack in the typical case.

### Closed intervals and half-open intervals

There are two ways to express the search range, both correct when used consistently:

- **[left, right]** includes both endpoints; initially left = 0 and right = n−1; candidates remain while left ≤ right.
- **[lo, hi)** includes lo but excludes hi; initially lo = 0 and hi = n; candidates remain while lo < hi.

If using a closed interval, after eliminating mid we update left = mid + 1 or right = mid − 1. If using a half-open interval to find a boundary, we can update lo = mid + 1 or hi = mid.

The formula **mid = lo + (hi − lo) / 2** with nonnegative indices avoids integer overflow from **(lo + hi) / 2** when the sum of the two indices is very large.

### Counterexample when data is unsorted

The sequence **[8, 1, 5, 3]** is not ascending. If you blindly run an algorithm to find **the first index with element ≥ 1** on this sequence, halving might return 0 because a[0] = 8; yet concluding that all positions from 0 onward qualify has no basis. For finding a key equal to 1, inspecting a few middle elements cannot prove the discarded half lacks 1.

Binary search may **accidentally** return the right answer on some unsorted data, but there is no guarantee. Before applying it, you must prove the ordering or monotonicity used to discard a half.

## 4. Lower bound, upper bound, and duplicate keys

On an **ascending** array, a binary search variant returning an arbitrary matching position is insufficient when the problem asks for the **first, last, or count**.

Definitions:

- **lowerBound(x):** smallest index i with a[i] ≥ x; returns n if no such index exists.
- **upperBound(x):** smallest index i with a[i] > x; returns n if none exists.

Both return values from **0 to n**. The value n is the **position right after the end of the array**, valid as an insertion point but invalid for accessing a[n].

Example with **a = [1, 2, 2, 2, 5, 7, 9]**:

| x | lowerBound(x) | upperBound(x) | Count equal to x |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| 2 | 1 | 4 | 3 |
| 4 | 4 | 4 | 0 |
| 5 | 4 | 5 | 1 |
| 9 | 6 | 7 | 1 |
| 10 | 7 | 7 | 0 |

We can deduce:

1. **x exists** when p = lowerBound(x) satisfies **p < n and a[p] == x**.
2. **First position** is p if x exists, otherwise −1.
3. **Last position** is upperBound(x) − 1 if x exists.
4. **Occurrence count** is upperBound(x) − lowerBound(x).
5. **Insert x before elements equal to x** at lowerBound(x); insert after elements equal to x at upperBound(x).
6. **Count elements with values in the closed range [L, R]**, with L ≤ R, as **upperBound(R) − lowerBound(L)**.

If L > R, the range is empty and the count is 0. Using the two bounds does not require incrementing R by 1, thus avoiding overflow at the maximum integer value.

### Lower bound invariant

With search interval [lo, hi), maintain:

- Every index before lo has value **< x**.
- Every index from hi to the end of the array has value **≥ x**.

~~~text
lowerBound(a, x):
    lo = 0
    hi = length(a)
    while lo < hi:
        mid = lo + (hi - lo) / 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo
~~~

The loop shrinks the candidate interval until lo == hi; this is the first position that can hold a value ≥ x. **Upper bound** uses the same template but changes the comparison to **a[mid] <= x** to find the first position > x. The two functions differ specifically in how they handle elements **equal to** x.

## 5. Standalone Java 17+ program

The example below demonstrates searching on the original sequence, creating a sorted copy, and then querying bounds and counting duplicate keys. Outputs use **0-based indexing**; exact-search functions return −1 if not found.

~~~java
import java.util.Arrays;

public class SearchOrderedVsUnorderedDemo {

    static int linearFirst(int[] a, int key) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] == key) {
                return i;
            }
        }
        return -1;
    }

    // First position with a[i] >= key, or a.length.
    static int lowerBound(int[] a, int key) {
        int lo = 0;
        int hi = a.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] < key) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    // First position with a[i] > key, or a.length.
    static int upperBound(int[] a, int key) {
        int lo = 0;
        int hi = a.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] <= key) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    static int firstSorted(int[] a, int key) {
        int p = lowerBound(a, key);
        return p < a.length && a[p] == key ? p : -1;
    }

    static int lastSorted(int[] a, int key) {
        int p = upperBound(a, key) - 1;
        return p >= 0 && a[p] == key ? p : -1;
    }

    static int countSorted(int[] a, int key) {
        return upperBound(a, key) - lowerBound(a, key);
    }

    static int countClosedRange(int[] a, int from, int to) {
        if (from > to) {
            return 0;
        }
        return upperBound(a, to) - lowerBound(a, from);
    }

    public static void main(String[] args) {
        int[] original = {7, 2, 9, 2, 5, 2, 1};
        System.out.println("Original: " + Arrays.toString(original));
        System.out.println("Linear 2: " + linearFirst(original, 2));
        System.out.println("Linear 4: " + linearFirst(original, 4));

        int[] sorted = original.clone();
        Arrays.sort(sorted);
        System.out.println("Ascending: " + Arrays.toString(sorted));
        System.out.println("Lower 2: " + lowerBound(sorted, 2));
        System.out.println("Upper 2: " + upperBound(sorted, 2));
        System.out.println("First 2: " + firstSorted(sorted, 2));
        System.out.println("Last 2: " + lastSorted(sorted, 2));
        System.out.println("Count 2: " + countSorted(sorted, 2));
        System.out.println("Count [2,7]: " + countClosedRange(sorted, 2, 7));
        System.out.println("Find 4: " + firstSorted(sorted, 4));
        System.out.println("Insert pos 4: " + lowerBound(sorted, 4));
        System.out.println("Find 9: " + firstSorted(sorted, 9));
    }
}
~~~

Save as **SearchOrderedVsUnorderedDemo.java**. Run with JDK 17 or newer:

~~~bash
javac SearchOrderedVsUnorderedDemo.java
java SearchOrderedVsUnorderedDemo
~~~

Output:

~~~text
Original: [7, 2, 9, 2, 5, 2, 1]
Linear 2: 1
Linear 4: -1
Ascending: [1, 2, 2, 2, 5, 7, 9]
Lower 2: 1
Upper 2: 4
First 2: 1
Last 2: 3
Count 2: 3
Count [2,7]: 5
Find 4: -1
Insert pos 4: 4
Find 9: 6
~~~

Explanation:

- On the original data, 2 first appears at index 1 and 4 does not appear.
- After sorting, the three 2s occupy [1,4), i.e., indices 1, 2, 3. They have **lower bound = 1** and **upper bound = 4**.
- The value range **[2,7]** contains **2, 2, 2, 5, 7**, so there are 5 elements.
- The number 4 is not in the sequence, but the insertion position preserving order is **4**, right before value 5.
- **original.clone()** preserves the original sequence. If replaced with **Arrays.sort(original)**, the returned indices would only make sense in the sorted array.
- `firstSorted` must check **p < a.length** before accessing a[p], because `lowerBound` can return n.

The program uses integers to keep the idea clear. For object data, an appropriate comparison relation and equality must be defined; you cannot mechanically use `==` to compare object contents.

## 6. Amortized/total time analysis: one search or many searches?

Suppose there are n elements and q exact-search queries on the same dataset.

| Strategy | Preparation | Each query | Auxiliary space and notes |
| --- | --- | --- | --- |
| Sequential scan | O(1) | O(n) worst case | O(1) if returning only position |
| Already ascending array + binary search | No re-sorting needed | O(log n) | O(1) for query |
| Sort then binary search | Typically around O(n log n), depending on sort algorithm | O(log n) | May need a copy to keep original data |
| HashSet/HashMap | O(n) expected to build index | O(1) expected, not guaranteed for all cases | O(n), does not maintain order |
| Self-balancing TreeSet/TreeMap | O(n log n) when inserting n keys sequentially | O(log n) | O(n), good for updates and neighbor queries |

If scanning q times, the worst-case total cost is **O(qn)**. If sorting once and searching q times, the typical total cost is around **O(n log n + q log n)**. For a single query on unsorted data, an O(n) scan is usually more reasonable than sorting upfront.

The O(n log n) complexity refers to **common efficient comparison-based sorting**; it is not a promise that every sorting algorithm and implementation has the same worst-case bound. In Java, examine the specific array type, comparator, and sorting API used.

If the sequence is **updated frequently**, maintaining a sorted array may require O(n) element shifts on insertion/deletion even though locating the position takes only O(log n). A self-balancing search tree can be preferable for O(log n) key operations, though it usually needs extra memory for nodes and links.

### Does a hash index replace binary search?

HashSet fits the question **does key x exist?**, and HashMap fits **key → value** mappings. However, a standard hash table does not provide ordering to naturally answer questions such as:

- What is the smallest key ≥ x or the largest key ≤ x?
- How many values lie in the range [L,R]?
- Output the values in [L,R] in ascending order.

If you need a list of **all original indices** for duplicate keys, a HashMap must store **key → list of indices**; mapping key → single index would miss other occurrences.

For dynamic datasets requiring order, TreeMap/TreeSet provide operations like **floor, ceiling, lower, higher**; if frequent rank and range-count queries in O(log n) are needed, an augmented tree storing subtree sizes may be required.

## 7. Searching and the random-access issue

Binary search O(log n) **in time** relies on the assumption that reading a[mid] takes O(1). Arrays and `ArrayList` normally satisfy this assumption. With `LinkedList`, accessing the middle element by index requires traversing many nodes; the number of **comparisons** stays small, but the total cost of fetching middle elements can be large.

Therefore, you cannot claim O(log n) for every structure merely from the name "binary search". You must also consider **how the data is stored**.

For **sorted linked lists**, sequential scanning is sometimes simpler and more competitive. For **very large arrays stored on disk** where random access incurs I/O cost, B-tree/B+ tree indexes or block-based storage are usually more suitable than scattered random reads.

## 8. Descending data, objects, and comparison relations

### Descending sequences

A descending sequence is still ordered, but the branches must flip direction. For example, to find the first position with a[i] ≤ x in a descending sequence, if a[mid] > x you must move to the **right**; elements on the left are even larger. Do not reuse the ascending `lowerBound` condition verbatim on descending data.

### Object data

In Java, the **==** operator on object references typically checks whether two references point to the same object, unlike **equals** for content. Sorting and binary search on objects use **Comparable** or **Comparator**. If a Comparator returns 0 for two keys, they are considered equal under the sort order; this may differ from `equals` if the design is inconsistent.

For example, if usernames are sorted case-insensitively but searched using case-sensitive comparison, the result may fail business expectations. Choose **a single consistent key definition and comparison relation** from sorting through searching.

### Standard APIs

- **Arrays.sort(array)** sorts the passed array in place. Use **clone()** or an appropriate copy if the original order must be preserved.
- **Arrays.binarySearch(sortedArray, key)** requires data already sorted according to the corresponding convention. When duplicates exist, the API **does not guarantee** returning the first or last occurrence.
- When **Arrays.binarySearch** does not find the key, it returns **−(insertionPoint) − 1**, not necessarily −1. The insertion point is decoded as **−result − 1** when result is negative.
- **Collections.binarySearch(list, key)** works on sorted lists, but total time still depends on list type and access cost.
- **HashMap/HashSet** rely on hashing and key equality, whereas **TreeMap/TreeSet** rely on key ordering.

If a problem requires returning the **first position, last position, or occurrence count**, use `lowerBound`/`upperBound` instead of assuming the arbitrary match returned by `Arrays.binarySearch` is the first position.

## 9. Search variants derived from monotonicity

Binary search is not limited to finding a **value equal to x** in an ascending array. The core requirement is **a boundary** separating two regions provable by comparison or a monotonicity condition.

- **Find the first position satisfying a predicate:** if a sequence of boolean values in order has only the pattern false...false, true...true, binary search can find the first true.
- **Find the smallest answer satisfying a requirement:** e.g., if resource amount k suffices, every larger amount also suffices. Prove monotonicity first, then search for the smallest feasible threshold.
- **Exponential search on an ordered sequence with unknown bound:** expand bounds 1, 2, 4, 8... to bracket a segment containing x, then run binary search inside that segment; a mechanism to check out-of-bounds indices is required.
- **Find the element closest to x in value:** on an ascending sequence, use `lowerBound(x)` to obtain a few neighboring candidates and compare distances; handle ties and boundaries carefully.

Do not apply binary search when the predicate oscillates like true, false, true or when the data has multiple rising and falling segments without proving a specialized search rule. A single comparison can discard half the domain only when monotonicity truly guarantees it.

## 10. Choosing a solution for each scenario

| Scenario | First approach to consider | Reason |
| --- | --- | --- |
| A few searches on an unsorted sequence | Linear search | No preprocessing cost |
| Already ascending sequence needing key lookup/count | Binary search, lower/upper bound | Finds boundaries in O(log n) |
| Unsorted sequence with very many existence checks | HashSet or HashMap | Build index once, fast average lookup |
| Need all original indices when keys can repeat | Scan or index key → list of indices | Preserves all occurrence information |
| Many value-range queries on static data | Sorted array + two bounds | Locate boundaries in O(log n), then read results |
| Many updates and neighbor-key queries | TreeMap/TreeSet or balanced tree | Maintains order across insertions/deletions |
| Non-monotonic search condition | Scan or specialized index structure | Cannot validly discard half the domain |
| Need smallest threshold satisfying a monotonic condition | Binary search on predicate | Exploits the false/true boundary |

If you must **print k elements**, even after locating the answer range with two bounds in O(log n), outputting the result still takes at least **O(k)**. The O(log n) time applies only to **locating the boundaries**, not printing arbitrarily many elements.

## 11. Common errors and boundary tests

1. **Using binary search on unordered data.** You cannot validly discard half the sequence.
2. **Sorting in place when original indices must be kept.** Post-sort indices no longer match pre-sort indices.
3. **Confusing [left,right] with [lo,hi).** Wrong loop conditions or `mid` updates easily cause missed elements or infinite loops.
4. **Reading a[n] when lowerBound returns n.** The insertion point n is out of array bounds.
5. **Forgetting duplicate keys.** One matching index is not necessarily the first, last, or count.
6. **Assuming Arrays.binarySearch always returns −1 when not found.** Negative values encode the insertion point.
7. **Using a Comparator inconsistent with the key definition.** Sort order and search condition must align.
8. **Assuming binary search is always O(log n) on LinkedList.** Middle-element access cost affects actual running time.
9. **Computing mid by adding left + right and dividing by 2.** Can overflow with large indices.
10. **Sorting before every query without weighing cost.** For a single search, linear scan is usually cheaper.

Test cases should include: **empty sequence**, **single element**, **first/last key**, **missing key smaller than min or larger than max**, **many duplicate keys**, **all elements equal**, **negative numbers**, **very large values**, **descending data**, and **range L > R**. For index-returning methods, clearly distinguish −1 from insertion points 0..n.

## 12. Self-check and takeaways

**Question 1.** On the unsorted sequence [5, 1, 5, 9], what does linear search for the first position of 5 return?  
**Answer:** **0**.

**Question 2.** On the ascending sequence [1, 2, 2, 4, 6], what are `lowerBound(2)` and `upperBound(2)`?  
**Answer:** **1 and 3**; there are two elements equal to 2.

**Question 3.** On the ascending sequence [1, 2, 2, 4, 6], what is `lowerBound(3)` when 3 is absent?  
**Answer:** **3**, the insertion point for 3 right before value 4.

**Question 4.** Why can binary search fail on [8, 1, 5, 3]?  
**Answer:** There is no ordering property to eliminate an entire half of the candidates after comparing the middle element.

**Question 5.** For the ascending sequence [1, 2, 2, 2, 5, 7, 9], how many elements belong to [2,5]?  
**Answer:** **upperBound(5) − lowerBound(2) = 5 − 1 = 4**.

**Question 6.** Given n unsorted records and only one exact-search query, what should be preferred?  
**Answer:** Usually **linear search O(n)**; no need to pay extra sorting cost.

**Key takeaway:** Linear search works on **unordered data** in O(n) worst-case time. Binary search uses **ordering plus random access** to achieve O(log n) and extends to lower/upper bounds, duplicate counting, insertion positions, and range queries. Before writing code, always lock down **the required output**, **whether the data is ordered**, **how duplicates are handled**, **preprocessing cost**, and **the conditions for discarding half the search range**.