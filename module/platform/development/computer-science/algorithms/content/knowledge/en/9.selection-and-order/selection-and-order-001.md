# Finding Minimum, Maximum, and Both Simultaneously

In the **selection and order** algorithm group, three basic requirements are finding the **minimum** element, finding the **maximum** element, or finding **both simultaneously** on the same dataset. They commonly appear when finding the lowest and highest prices, lowest and highest scores, earliest and latest times, or boundary values of data.

An intuitive approach is to sort the entire dataset and take both ends. However, if only min/max is needed, sorting is unnecessary: **a single O(n) scan** suffices to find one extremum; while **comparing elements in pairs** finds both with fewer comparisons than two independent scans, even though the asymptotic complexity remains O(n).

## 1. Problem Definition and Output Contract

Given a sequence **a[0..n−1]** of n elements comparable under an ordering relation.

- **Minimum:** find m such that m ≤ a[i] for all valid i.
- **Maximum:** find M such that M ≥ a[i] for all valid i.
- **Simultaneous min–max:** return the pair (m, M) after examining the data.
- **Argmin/argmax:** instead of returning only the value, return the **index** where the extremum appears.
- **Set of extremum positions:** if the extremum value appears multiple times, return all positions satisfying the condition.

Example with **[8, 3, 5, 2, 7, 4, 6, 1]**:

- Minimum value: **1**, at index **7**.
- Maximum value: **8**, at index **0**.
- If both are needed, result: **(1, 8)**.

**"Minimum" and "maximum" must be based on the same comparison rule**. For integers, the natural order is arithmetic order; for records, comparison may need to be by price, score, time, or key specified by the problem.

### Empty Sequence, Single Element, and Duplicate Values

- If **n = 0**, min and max are **undefined** unless a default value or special convention exists. The API may throw an exception or return an empty Optional; one must not access a[0] by default.
- If **n = 1**, the single element is simultaneously both min and max, **requiring no comparisons between elements**.
- If there are **multiple elements equal to the extremum**, the problem must specify whether to take the **first**, **last**, or all positions. The min/max value itself remains unchanged.
- If all elements in the sequence are equal, **min = max**; these do not necessarily represent two distinct records.

In the Java example below, indices start at **0**, and when multiple values are equal, we prefer the **smallest index** for both argmin and argmax.

## 2. Finding the Minimum with a Single Scan

Initialize the min candidate with the first element. For each subsequent element, compare it with the current min and update if smaller:

~~~text
minIndex = 0
for i = 1 .. n-1:
    if a[i] < a[minIndex]:
        minIndex = i
return minIndex
~~~

**Loop invariant:** before examining a[i], a[minIndex] is the smallest value in the examined segment **a[0..i−1]**. After comparing a[i] with that value, minIndex is the smallest position in **a[0..i]**. When finished, this is the min of the entire sequence.

For n ≥ 1, if each remaining element is checked exactly once:

- Number of value comparisons: **n − 1**.
- Time: **Θ(n)**.
- Auxiliary space: **O(1)** if keeping only the extremum value or index.

When using the condition **a[i] < a[minIndex]** (without equality), the first occurrence of the minimum is preserved. If **≤** is used, updating on equal elements shifts the index to the **last occurrence**.

### Why can't finding the minimum be guaranteed with fewer than n−1 comparisons?

In a model where ordering relationships can only be inferred from **pairwise element comparisons**, to confirm a candidate is the minimum, every other element must have been proven **unable to be the minimum**, meaning it must have "lost" at least one comparison. A comparison between two elements can directly eliminate at most one min candidate. Therefore, at least **n−1** comparisons are required in the worst case. A single scan achieves this exact bound, so it is optimal in comparison count under that model.

## 3. Finding the Maximum with a Single Scan

Reverse the comparison direction:

~~~text
maxIndex = 0
for i = 1 .. n-1:
    if a[i] > a[maxIndex]:
        maxIndex = i
return maxIndex
~~~

Invariant: after examining i, a[maxIndex] is the largest in the entire segment read so far. Like min, finding max requires **n−1** comparisons in the worst case and uses **O(1)** auxiliary space.

The condition **>** keeps the first occurrence position of max when equal elements exist; the condition **≥** selects the later equal element.

### Two Independent Scans to Get Both Min and Max

A simple approach is:

1. Scan to find min: **n−1** comparisons.
2. Scan again to find max: **n−1** comparisons.

In total for n ≥ 1:

**C₂scan(n) = 2(n−1) = 2n−2** value comparisons.

Both still run in **Θ(n)** time and **O(1)** auxiliary space, but when n is large we can save additional comparisons by **processing two elements at a time**.

It is also possible to write a single loop, but if each element is compared against both min and max, the total number of comparisons is still **2n−2**. The improvement of the pairwise method lies in **reducing the number of comparisons**, not merely reducing the number of for-loops.

## 4. Finding Min and Max Simultaneously in Pairs

**Idea:** take two unprocessed elements and compare them with **each other first**. Then:

- The smaller (or equal) element of the pair only needs to be compared against the **global min**.
- The larger (or equal) element of the pair only needs to be compared against the **global max**.

Because the order within the pair is already known, there is **no need** to compare both elements against both min and max.

For each full pair, we use **3 value comparisons**:

1. Compare the two elements in the pair: determine the local min candidate and local max candidate.
2. Compare the local min candidate with the global min.
3. Compare the local max candidate with the global max.

If each element were processed independently, each pair would take **4 comparisons** (each element compared against both min and max). By assigning roles within the pair, one comparison is saved per pair after initialization.

### Initialization When n Is Even

If n = 2k:

1. Compare **a[0]** and **a[1]** exactly **once** to initialize min and max.
2. There are n−2 elements remaining, i.e. **(n−2)/2** pairs.
3. Each pair adds 3 comparisons.

Thus:

**Cpair(n) = 1 + 3(n−2)/2 = 3n/2 − 2** when n is even and n ≥ 2.

For example, n = 8: two scans need **14** comparisons; pairwise needs **10**.

### Initialization When n Is Odd

If n = 2k + 1:

1. Set **a[0]** to be both min and max, requiring no comparison.
2. There are n−1 elements remaining, i.e. **(n−1)/2** pairs.
3. Each pair uses 3 comparisons.

Thus:

**Cpair(n) = 3(n−1)/2** when n is odd.

For example, n = 7: two scans need **12** comparisons; pairwise needs **9**. When n = 1, the formula yields **0**.

Combined for all n ≥ 1, the number of comparisons of the pairwise method is:

**Cpair(n) = ⌈3n/2⌉ − 2.**

This value is smaller than **2n−2** when data is sufficiently large and saves about **25% of value comparisons** as n grows. Both still belong to **Θ(n)** time.

## 5. Tracing the Pairwise Method

Initial sequence:

~~~text
a = [8, 3, 5, 2, 7, 4, 6, 1]
index 0  1  2  3  4  5  6  7
~~~

With n = 8 even, compare a[0] = 8 with a[1] = 3 to initialize:

**min = 3**, **max = 8**, using **1 comparison**.

| Pair under consideration | In-pair comparison | Compare with current min | Compare with current max | New min | New max | Total comparisons |
| --- | --- | --- | --- | ---: | ---: | ---: |
| (5, 2) | 2 is smaller than 5 | 2 < 3 | 5 > 8 is false | 2 | 8 | 4 |
| (7, 4) | 4 is smaller than 7 | 4 < 2 is false | 7 > 8 is false | 2 | 8 | 7 |
| (6, 1) | 1 is smaller than 6 | 1 < 2 | 6 > 8 is false | 1 | 8 | 10 |

Result: min = 1 at index 7, max = 8 at index 0, total **10 value comparisons**.

### Invariant and Proof of Correctness

After processing the first several pairs, maintain:

- **minIndex** points to the smallest element among all processed elements.
- **maxIndex** points to the largest element among all processed elements.
- Unprocessed elements do not affect the correctness of the extrema over the examined portion.

When adding a pair (x, y), let small be the smaller element and large be the larger element:

- Since **small ≤ large**, if any element in the pair can reduce min, **small** suffices as the candidate; only small needs to be compared with the current min.
- Since **large ≥ small**, if any element in the pair can increase max, **large** suffices as the candidate; only large needs to be compared with the current max.

After both updates, the invariant continues to hold for all elements examined so far. At the end of the array, the global min/max are exact.

With duplicate values, a pair still has a small and a large **by role**; they may actually be the same position chosen as representative. If preserving the first occurrence position is required, the **equality** case must also be handled properly.

## 6. Java 17+: Complete Program Counting Comparisons

The program below implements both **two scans** and the **pairwise method**. Both return the min/max values, their **first** occurrence indices, and the number of comparisons **between data values**. Comparing **indices** to break ties is not counted as a data-key comparison.

~~~java
import java.util.Arrays;

public class MinMaxSelectionDemo {

    record Result(int min, int minIndex, int max, int maxIndex,
                  int comparisons) {}

    private static void requireNonEmpty(int[] a) {
        if (a == null || a.length == 0) {
            throw new IllegalArgumentException("array must be nonempty");
        }
    }

    // Independent scans to find min and max.
    static Result twoScans(int[] a) {
        requireNonEmpty(a);
        int minIndex = 0;
        int maxIndex = 0;
        int comparisons = 0;

        for (int i = 1; i < a.length; i++) {
            comparisons++;
            if (Integer.compare(a[i], a[minIndex]) < 0) {
                minIndex = i;
            }
        }

        for (int i = 1; i < a.length; i++) {
            comparisons++;
            if (Integer.compare(a[i], a[maxIndex]) > 0) {
                maxIndex = i;
            }
        }

        return new Result(a[minIndex], minIndex, a[maxIndex],
                          maxIndex, comparisons);
    }

    // Simultaneous min + max: 3 comparisons per remaining pair.
    static Result pairwiseMinMax(int[] a) {
        requireNonEmpty(a);
        int minIndex;
        int maxIndex;
        int next;
        int comparisons = 0;

        if (a.length % 2 == 0) {
            // Even n: initialize from the first pair with 1 comparison.
            int c = Integer.compare(a[0], a[1]);
            comparisons++;
            minIndex = (c <= 0) ? 0 : 1;
            maxIndex = (c >= 0) ? 0 : 1;
            next = 2;
        } else {
            // Odd n: first element is both min and max.
            minIndex = 0;
            maxIndex = 0;
            next = 1;
        }

        for (int i = next; i + 1 < a.length; i += 2) {
            // 1) Pick small/large candidate of the pair.
            int c = Integer.compare(a[i], a[i + 1]);
            comparisons++;
            int smallIndex = (c <= 0) ? i : i + 1;
            int largeIndex = (c >= 0) ? i : i + 1;

            // 2) Update min; on equal values, prefer earlier index.
            int minCmp = Integer.compare(a[smallIndex], a[minIndex]);
            comparisons++;
            if (minCmp < 0
                    || (minCmp == 0 && smallIndex < minIndex)) {
                minIndex = smallIndex;
            }

            // 3) Update max; on equal values, prefer earlier index.
            int maxCmp = Integer.compare(a[largeIndex], a[maxIndex]);
            comparisons++;
            if (maxCmp > 0
                    || (maxCmp == 0 && largeIndex < maxIndex)) {
                maxIndex = largeIndex;
            }
        }

        return new Result(a[minIndex], minIndex, a[maxIndex],
                          maxIndex, comparisons);
    }

    static void show(int[] a) {
        Result slow = twoScans(a);
        Result pair = pairwiseMinMax(a);

        System.out.println("Array: " + Arrays.toString(a));
        System.out.printf(
                "Two scans: min=%d@%d, max=%d@%d, comparisons=%d%n",
                slow.min(), slow.minIndex(),
                slow.max(), slow.maxIndex(), slow.comparisons());
        System.out.printf(
                "Pairwise: min=%d@%d, max=%d@%d, comparisons=%d%n",
                pair.min(), pair.minIndex(),
                pair.max(), pair.maxIndex(), pair.comparisons());
    }

    public static void main(String[] args) {
        show(new int[] {8, 3, 5, 2, 7, 4, 6, 1});
        show(new int[] {4, 2, 9, 2, 9, 7, 1});
        show(new int[] {5, 5, 5, 5, 5});
        show(new int[] {42});
    }
}
~~~

Save as **MinMaxSelectionDemo.java** and run with JDK 17 or higher:

~~~bash
javac MinMaxSelectionDemo.java
java MinMaxSelectionDemo
~~~

**Exact output:**

~~~text
Array: [8, 3, 5, 2, 7, 4, 6, 1]
Two scans: min=1@7, max=8@0, comparisons=14
Pairwise: min=1@7, max=8@0, comparisons=10
Array: [4, 2, 9, 2, 9, 7, 1]
Two scans: min=1@6, max=9@2, comparisons=12
Pairwise: min=1@6, max=9@2, comparisons=9
Array: [5, 5, 5, 5, 5]
Two scans: min=5@0, max=5@0, comparisons=8
Pairwise: min=5@0, max=5@0, comparisons=6
Array: [42]
Two scans: min=42@0, max=42@0, comparisons=0
Pairwise: min=42@0, max=42@0, comparisons=0
~~~

**Detailed explanation:**

- **Result** is a Java record storing min, minIndex, max, maxIndex, and comparisons; Java automatically generates accessors such as **min()** and **maxIndex()**.
- **requireNonEmpty** explicitly defines the null or empty array case: throws **IllegalArgumentException**, instead of accessing a[0] and hitting an unintended error.
- **twoScans** compares n−1 times in each loop, counting **2n−2** comparisons.
- **pairwiseMinMax** handles even/odd n so no element is missed. Each pair after initialization uses exactly **3 calls to Integer.compare**.
- When two elements in a pair are equal, the expressions **c <= 0** and **c >= 0** both choose the first element of the pair for both roles; thus the second element is not preferred merely for having an equal key.
- When a new extremum candidate has the same value as the old extremum, the condition **smallIndex < minIndex** or **largeIndex < maxIndex** ensures returning the **first occurrence index across the whole sequence**.
- In the sequence of all 5s, min and max are both 5 and the selected index is 0 for both.
- **Integer.compare** is safer than subtracting two numbers for comparison, because subtraction can overflow with very large opposite-sign int values.

The program **does not sort or modify the input array**. Both algorithms keep a constant number of variables, so auxiliary space is **O(1)**, excluding the input data or the small result object.

## 7. Performance Comparison

| Problem / method | Worst-case comparisons | Time | Auxiliary space |
| --- | --- | --- | --- |
| Find min only, scan | n−1 | Θ(n) | O(1) |
| Find max only, scan | n−1 | Θ(n) | O(1) |
| Min and max, two independent scans | 2n−2 | Θ(n) | O(1) |
| Min and max, pairwise processing | ⌈3n/2⌉−2 | Θ(n) | O(1) |
| Sort then take both ends with standard comparison sort | Usually Θ(n log n) to sort all | Usually O(n log n) | Depends on algorithm |

The comparison count formulas in the table assume **n ≥ 1**, ordered elements, and exact application of the corresponding implementation pattern.

**Fewer comparisons do not imply a different Big-O order.** Both independent scanning and pairwise processing are Θ(n), though the pairwise method saves a constant-factor cost. In real systems, memory access cost, branching, comparator calls, and compiler optimizations can also matter; benchmark when absolute performance is critical.

### Is the pairwise method optimal in comparison count?

In the **general comparison model** and in the worst case with distinguishable elements, finding min and max simultaneously requires at least **⌈3n/2⌉−2** comparisons when n ≥ 2; for n = 1 it requires 0. The pairwise method matches this bound exactly, making it **optimal in worst-case comparison count**, rather than merely slightly faster than two scans.

Intuition behind the lower bound: initial comparisons classify candidates into "possibly maximum" and "possibly minimum"; confirming min requires eliminating all min contenders, and confirming max requires eliminating all max contenders. A comparison between two never-compared elements can contribute to classifying both simultaneously, so pairing them from the start is advantageous. Afterward, enough comparisons are still needed to find the best element in each candidate group. An adversary argument in the comparison model establishes the lower bound above.

Do not apply this lower bound as a claim across all computational models: if the data has special value domains and information, stronger operations than pairwise comparison exist, or bounds are known in advance, specific assumptions may be exploited.

## 8. When First/Last Indices or All Extrema Are Needed

**Min/max values** and **argmin/argmax positions** are two different output types.

With **[4, 2, 9, 2, 9, 7, 1]**:

- min = 1 at index **6**;
- max = 9 at indices **2 and 4**;
- under the first-position rule, argmax = **2**.

To return the **last position**, when two values are equal choose the **larger** index consistently, including when assigning roles within a pair. Do not merely flip the global update inequality while forgetting to handle equal elements within the same pair.

To return **all extremum positions**, a simple and reliable approach is:

1. Find the min and max values using one of the methods above.
2. Scan the sequence one more time to collect all i such that a[i] equals min or max.

The cost remains **O(n + k)** for the k actually output positions, often written as O(n) when counting only input elements; output memory depends on k. If min = max, one must define whether each position is listed in both sets or only once in a combined result.

### Min/max on a Subarray

If asked for the extremum on a subarray **[L,R]** once, that segment can be scanned in O(R−L+1). If there are **many queries** over multiple ranges, rescanning each segment repeatedly may be suboptimal:

- **Sparse table** supports static range min/max queries after preprocessing, typically O(1) per query for idempotent operations like min/max, but updates are inconvenient.
- **Segment tree** supports range min/max queries and point updates, typically O(log n) after building the tree.
- **Monotonic deque** supports min/max of all sliding windows of length k in O(n) total time.

These data structures solve the **range extremum query problem**, which differs from the single request "find the min and max of the entire array once."

## 9. Streaming Data and Parallel Processing

### Data Streams (Streaming)

When elements arrive sequentially and storing all of them is unnecessary, one can maintain:

- **currentMin**: the min of all data received so far.
- **currentMax**: the max of all data received so far.
- **count** or sequence index to determine the first/last position if needed.

Each new element is compared against current min and max, with **O(1)** update cost and **O(1)** space if keeping only the two extrema. For long streams where n is unknown beforehand, this approach is simpler than waiting for pairs; holding one element to compare pairwise is also possible, provided the final element is handled if the stream stops at an odd count.

### Parallel and Distributed Processing

Partition the data into chunks. Each worker computes **localMin, localMax** for its chunk; then merge the result pairs:

**merge((m₁, M₁), (m₂, M₂)) = (min(m₁,m₂), max(M₁,M₂)).**

The merge operation is **associative** by value, making it suitable for parallel reduction. If the first index is needed when multiple elements are equal, merge using the rule "smaller/larger value wins; on ties, **smaller global index wins**." Chunks must carry original indices or a consistent position identifier.

Distinguish **total work** from **parallel runtime (span)**. Chunking does not eliminate the need to read all elements; it only allows multiple parts to be inspected concurrently when appropriate resources are available.

## 10. Comparing Objects and Error-Prone Cases

### Extreme Integer Values

Do not write **a − b** to compare two int values, as overflow can occur. For example, a number near Integer.MIN_VALUE and one near Integer.MAX_VALUE can produce a difference not representable as an int. Use **Integer.compare(a,b)**, **Long.compare**, or an appropriate Comparator.

Do not initialize min to 0 or max to 0 without guarantees on the data domain:

- With all positive numbers, initializing min to 0 is wrong.
- With all negative numbers, initializing max to 0 is wrong.

Initialize from the **first actual element** or use a sentinel proven appropriate and handled correctly.

### Comparing Floating-Point Numbers and NaN

For float/double, specify how **NaN**, **+0.0/−0.0**, and **+∞/−∞** are handled. Arithmetic comparisons using < or > with NaN usually return false, so a simple scan cannot be assumed to induce a consistent total order. If Java's ordering is required, use **Double.compare** or **Comparator.comparingDouble** and understand that data type's ordering conventions.

### Multi-Field Records

Suppose we want the person with the **lowest score**, breaking ties by smallest ID: the comparison criterion must be (score ASC, id ASC). If we want the person with the highest score, also breaking ties by smallest ID, the max criterion is **not necessarily the complete reversal** of the min criterion, because the ID tie-breaker direction may stay the same. Define the two ordering relations clearly or choose a unified rule per requirements.

### No Need to Sort

If the problem only asks for min/max, **sorting** adds overhead without providing other needed results. Comparison-based sorting algorithms typically take Θ(n log n) with common optimal methods, whereas min/max is selected directly in Θ(n). However, if the sequence is **already sorted** in ascending order and supports random access, min = first element and max = last element, taking only O(1) to read both values; this exploits **already-known order**, rather than finding extrema from unknown data.

## 11. Common Mistakes and Edge-Case Testing

1. **Forgetting to check for an empty array.** Accessing a[0] at n = 0 causes an error; a clear return contract is required.
2. **Initializing min/max to 0.** Fails when all elements share the same sign or the domain does not contain 0.
3. **Finding both by sorting.** O(n log n) is unnecessary if only the two extrema are needed.
4. **Confusing number of passes with number of comparisons.** A single for-loop comparing against both min and max can still use 2n−2 comparisons.
5. **For even n, forgetting to initialize from the first two elements.** Causes missing an element or miscounting comparisons.
6. **For odd n, processing pairs from index 0 without handling the leftover element.** Can go out of bounds or skip an element.
7. **Using ≤ / ≥ without defining tie-breaking conventions.** First/last occurrence indices can flip when duplicates exist.
8. **Updating only one extremum per pair.** Both min and max must be updated from the two role-assigned candidates.
9. **Miscounting comparisons by including index checks.** When analyzing the key-comparison model, index/tie conditions differ from value comparisons.
10. **Using subtraction to compare ints.** Can overflow; use Integer.compare.
11. **Confusing whole-array min/max algorithms with range min/max queries.** Multiple range queries require dedicated data structures.
12. **Claiming every min/max method uses exactly ⌈3n/2⌉−2 comparisons.** That applies to the proper pairwise method and is the optimal bound in the comparison model, not a formula for every implementation.

| Input sequence | Min | Max | Two scans | Pairwise |
| --- | ---: | ---: | ---: | ---: |
| [42] | 42 | 42 | 0 | 0 |
| [2,1] | 1 | 2 | 2 | 1 |
| [3,1,2] | 1 | 3 | 4 | 3 |
| [5,5,5,5,5] | 5 | 5 | 8 | 6 |
| [-3,-8,-1,-5] | −8 | −1 | 6 | 4 |
| [8,3,5,2,7,4,6,1] | 1 | 8 | 14 | 10 |

Test all of the following: empty array, n = 1, n = 2, even/odd n, ascending, descending, all equal elements, extrema at start/end, negative numbers, Integer.MIN_VALUE, Integer.MAX_VALUE, and multiple positions sharing the extremum. Also compare the pairwise method's results against independent scanning across many small arrays to catch boundary bugs.

## 12. Self-Check Exercises

**Question 1.** For n = 10, how many comparisons do two scans and the pairwise method use respectively?  
**Answer:** Two scans use 2(10−1) = **18**; pairwise uses 3×10/2−2 = **13**.

**Question 2.** For n = 9, how many comparisons does the pairwise method use?  
**Answer:** 3(9−1)/2 = **12**.

**Question 3.** Why does processing a pair take three instead of four comparisons?  
**Answer:** Compare the two elements in the pair first to see which one can decrease min and which one can increase max; then compare each candidate only with its corresponding extremum.

**Question 4.** For a = [5,1,5,1], if the first index of min and max is required, what is the result?  
**Answer:** min = 1 at index **1**, max = 5 at index **0**.

**Question 5.** Why do both ways of finding min/max have Θ(n) complexity?  
**Answer:** Both must inspect all n elements in the general case; the pairwise method only reduces the **constant factor of comparisons**, not the linear order.

**Question 6.** If data is already sorted ascending and guaranteed unchanged, where are the min and max of the whole array?  
**Answer:** Min is at the first element, max is at the last element; reading both elements takes O(1) on a random-access array.

## 13. Key Takeaways

- **One extremum:** single scan, **n−1 comparisons**, Θ(n) time, O(1) auxiliary space.
- **Two extrema, independently:** **2n−2 comparisons**.
- **Two extrema, pairwise:** **⌈3n/2⌉−2 comparisons** for n ≥ 1; achieves the worst-case optimal bound in the comparison model.
- **Essence of the savings:** each pair requires one internal comparison, then only the **min candidate** is compared against min and the **max candidate** against max.
- **Choosing indices correctly:** keep handling consistent for equal elements, empty cases, and the problem's comparison relation.

Do not sort when only selecting min/max. Prefer a single scan when simplicity is desired; use the pairwise method when reducing comparisons matters while keeping O(1) auxiliary space.