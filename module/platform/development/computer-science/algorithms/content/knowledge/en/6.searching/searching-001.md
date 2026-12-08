# Linear Search and Early Stopping Conditions

**Linear search (sequential search)** checks the elements of a sequence one by one to find an element that satisfies a condition. This is a fundamental search method that works even when the data is unsorted and there is no supporting index structure. The strength of this technique lies in its simplicity and easily provable correctness. However, **where the loop stops** directly affects the result, the number of checks, and the conditions under which it applies.

This lesson focuses on two questions: (1) when you can return a result immediately upon encountering a matching element; (2) when you can conclude that **no remaining element** can match, and thus stop early correctly.

**Objectives:** write algorithms to find the first or last position as required; explain loop invariants; use valid early stopping conditions on ordered sequences; recognize counterexamples when data is unsorted; count comparisons and analyze best/worst/average cases; implement and test in Java 17+.

## 1. A search problem must specify the exact result

Given a sequence `a[0], a[1], ..., a[n−1]`, an integer `target`, and **0-based** indexing. The phrase "find the element target" is not enough to choose a stopping point. Some common contracts are:

| Goal | Return value required | Can we stop at the first match from the left? |
|---|---|---|
| Check existence | `true` if at least one element equals `target` | **Yes** |
| Find first index | Smallest index `i` satisfying `a[i] == target`, or `-1` if absent | **Yes** |
| Find any position | Any valid index with matching value, or `-1` | **Yes** |
| Find last index | Largest index `i` with matching value, or `-1` | **No**, if scanning from the left on a sequence with no known ordering rule |
| Count occurrences | Number of indices `i` with `a[i] == target` | **No**, if remaining elements have not been ruled out |
| List all positions | List of all matching indices, in the required order | **No**, unless there is a rule bounding the rest |

For example, with `a = [8, 3, 9, 3, 6]` and `target = 3`: the first index is 1; the last index is 3; the count is 2; any position can be 1 or 3. If it stops at index 1, the algorithm is **correct for the "first" question** but **wrong for the "last" or "count all" question**.

We should also clarify: Is an empty array valid? Can elements repeat? Does "equal" mean `==` for primitive types, `equals` for objects, or a comparison defined by the problem statement? If not found, should it return `-1`, `null`, an optional value, or throw an exception? The examples below use an `int[]` array and return `-1` when not found.

## 2. Basic linear search algorithm

Suppose `a` is an unsorted integer array and we need the **first occurrence position** of `target`:

~~~java
static int firstIndex(int[] a, int target) {
    for (int i = 0; i < a.length; i++) {
        if (a[i] == target) {
            return i;
        }
    }
    return -1;
}
~~~

This is an illustrative Java method that must be placed inside a class to compile standalone. How it works:

1. Traverse from index 0 to `n−1`.
2. On each check, if `a[i] == target`, return `i` immediately.
3. If the entire sequence has been checked without finding it, return `-1`.

When finding the **first index**, there is no need to inspect anything after the first matching element: every subsequent position has an index larger than `i`, so it cannot improve the "smallest" answer. This is **early stopping because the goal has been met**, and it requires no sorting of the array at all.

Important properties: the algorithm does not require positive values, does not require distinct elements, does not require a large or small size, and does not require auxiliary memory that grows with `n`.

## 3. Proving correctness with a loop invariant

For the first-position algorithm above, the invariant before the check at index `i` is:

**"All elements with index smaller than i have been checked and are all different from target."**

- **Initialization:** when `i = 0`, no element precedes `i`, so the invariant holds.
- **Maintenance:** if `a[i] != target`, incrementing `i` by 1 guarantees that all indices smaller than the new `i` do not match.
- **Termination upon finding:** if `a[i] == target`, the invariant proves there is no matching element at any index smaller than `i`. Returning `i` therefore returns the **first occurrence**.
- **Termination upon exhausting the sequence:** when `i = n` without returning, every element has been checked and differs from target; returning `-1` is correct.

This proof structure also shows **why stopping immediately when encountering a value greater than target on an unsorted sequence is wrong**: the invariant only states facts about the scanned portion, and proves nothing about what the unscanned portion contains.

Counterexample:

`a = [10, 2, 7, 3], target = 3`.

If at `a[0]=10` we stop because `10 > 3`, the algorithm returns `-1`, yet `a[3]=3`. The "greater than target" condition only allows ruling out the rest when the data has an **appropriate ordering guarantee**.

## 4. Cost analysis: best, worst, and average cases

Let `n = a.length` and count one key comparison when executing `a[i] == target`.

| Case | Number of key comparisons | Time in RAM model |
|---|---:|---|
| Empty array `n=0` | 0 | Θ(1) for the call and return |
| `target` at index 0, `n>0` | 1 | Θ(1) |
| First occurrence at index `k` | `k+1` | Θ(k+1) |
| `target` absent | `n` | Θ(n) when `n>0` |
| Appears only at the last position | `n` | Θ(n) |

**Best case:** with `n>0` and target at the first position, only one comparison is needed, so Θ(1).

**Worst case:** target is absent or first appears at the end of the sequence, requiring checks of all n elements, so Θ(n).

**Average case:** requires an **input distribution assumption**. For example, if target is guaranteed to appear exactly once and its position is uniformly distributed over `0..n−1`, the expected number of comparisons is:

`E[C] = (1 + 2 + ... + n)/n = (n+1)/2 = Θ(n)`.

If there is a probability of not finding it, multiple occurrences are possible, or position probabilities are not uniform, the expected value must be recalculated. Do not say "on average it is n/2" without stating the assumption.

**Do not confuse O(n) with always running n times:** O(n) is an asymptotic upper bound. Early stopping reduces the number of checks on many inputs and can improve practical performance, but **it does not turn the worst case from O(n) into O(1)**.

In terms of auxiliary space, the algorithm stores only an index variable and parameters, so **Θ(1)**. When the input is passed as an existing array, the memory of the original array is not counted toward auxiliary space.

## 5. Early stopping upon finding: goal-dependent conditions

**First condition:** the current element already provides an answer sufficient to finish the job.

- Finding **existence**: only one matching element is needed.
- Finding **first index**: when traversing left to right, the first matching index is the smallest.
- Finding **last index**: when traversing right to left, the first matching index encountered in that direction is the largest.
- Finding **any** position satisfying the condition: can return immediately upon encountering a suitable position.
- Finding an **optimal value** (e.g., minimum/maximum) or **all** results: seeing one candidate is not necessarily enough, unless there is a proof that it is already optimal or no other candidates remain.

Example of finding the last index on an unsorted array by going from right to left:

~~~java
static int lastIndex(int[] a, int target) {
    for (int i = a.length - 1; i >= 0; i--) {
        if (a[i] == target) {
            return i;
        }
    }
    return -1;
}
~~~

Even if the data is unsorted, scanning backward guarantees that the first matching position when scanning from the right has the **largest index**. If a problem forces forward-only streaming traversal (cannot go backward), we must store the latest matching position and continue reading to the end to find the "last" one.

Whether the exact same `return` statement is right or wrong depends on the **definition of the required return value**, not merely on whether `a[i] == target` is true.

## 6. Early stopping thanks to an ascending sorted sequence

Suppose the specification guarantees the array is sorted in **nondecreasing order**:

`a[0] ≤ a[1] ≤ ... ≤ a[n−1]`.

Find the first occurrence of target by scanning from left to right:

~~~java
static int firstIndexSorted(int[] a, int target) {
    for (int i = 0; i < a.length; i++) {
        if (a[i] == target) {
            return i;
        }
        if (a[i] > target) {
            break;
        }
    }
    return -1;
}
~~~

This is also an illustrative method placed in a Java class. Besides stopping when found, the algorithm stops early when **`a[i] > target`**. Why is this valid?

Because the array is nondecreasing, for every `j > i` we have `a[j] ≥ a[i] > target`. Thus **no remaining position can equal target**, so returning `-1` is correct.

Seen through the invariant, the scanned part does not contain target; upon encountering an element greater than target, **the entire unscanned part is also proven not to contain target**. This additional proof allows stopping before reaching the end of the array.

### Example with duplicates

`a = [1, 3, 3, 3, 6, 8]`:

- Search `target = 3`: compares 1, 3 in turn; encounters 3 at index 1 and returns 1, which is the **first position**.
- Search `target = 4`: compares 1, 3, 3, 3, 6; encounters 6 > 4 and can stop, returning -1. No need to check 8.
- Search `target = 0`: encounters first element 1 > 0, returns -1 after **one** comparison.
- Search `target = 9`: no element exceeds 9, must traverse all six elements, returns -1.

Important note: **early stopping on a sorted array does not change the worst-case Θ(n)**. If target is greater than all elements or appears at the end of the array, it still must check all n elements.

### Descending array reverses the condition

If `a[0] ≥ a[1] ≥ ... ≥ a[n−1]` and we traverse left to right to find target, we can conclude the rest cannot match when encountering **`a[i] < target`**, because all subsequent elements are no greater than `a[i]`. Using `a[i] > target` as for an ascending array would be wrong.

### Do not confuse `>=` with `>`

If the code checks `if (a[i] >= target) break;` **before** the equality condition, it will miss target itself. For a position-finding algorithm, equality must be checked first, then the exclusion condition. One could write a combined branch `if (a[i] >= target) return a[i] == target ? i : -1;`, though separating the two conditions is usually easier to read and verify.

## 7. Finding the last occurrence in an ascending array

When there are duplicate elements, finding the last occurrence cannot return immediately upon scanning from the left and seeing target for the first time. There are two correct ways:

**Method 1: scan from the left, recording the most recent matching index.** Upon encountering an element greater than target, it can stop due to the ascending order. If the number of targets can be large, it must walk past all elements equal to target to know the last position.

**Method 2: scan from right to left and return immediately upon seeing target.** Since it moves from larger to smaller indices, this is the last position. It can stop early if it encounters an element **smaller than** target, because all remaining elements to the left are no larger than the element just seen:

~~~java
static int lastIndexSorted(int[] a, int target) {
    for (int i = a.length - 1; i >= 0; i--) {
        if (a[i] == target) {
            return i;
        }
        if (a[i] < target) {
            break;
        }
    }
    return -1;
}
~~~

With `[1,3,3,3,6,8]` and target 3, backward scanning compares 8, 6, 3; returns index 3 after three steps. If target is 4, it scans 8, 6, 3 and stops when 3 < 4, returning -1.

The difference between "first" and "last" shows that **traversal direction is also an aspect of the early stopping condition**.

## 8. When must value-based early stopping NEVER be used?

Every exclusion rule must rest on a **guarantee about the unseen elements**. The following situations do not qualify:

1. **Unsorted sequence:** seeing a number larger than target does not prove subsequent numbers are also large. Counterexample `[10,2,7,3]`, target 3.
2. **Only a subarray is sorted:** seeing a value exceeding target in the first segment does not imply later segments follow the corresponding order.
3. **Sort order does not match the search comparator:** e.g., the sequence is sorted by a signed comparator but searched with an unsigned comparator; the `>` rule may no longer hold under the search criterion.
4. **Data mutates during traversal:** if elements are added, modified, or swapped without preserving the ordering condition, proofs assuming an immutable sequence do not apply.
5. **Goal requires all positions or the occurrence count:** stopping right after seeing one matching index does not satisfy the requirement.
6. **Comparison condition is non-transitive or unstable:** if the comparison has side effects or returns results that change over time, ordering-based deductions cannot be applied arbitrarily.

With an unsorted data stream, merely having read `k` elements tells you nothing certain about the rest. To prove target is absent, in the worst case **all elements must be checked**. This is why the correctness and the Θ(n) worst-case bound of linear search are directly linked.

### General invariant of early stopping

Every early stop requires one of two proofs:

- **Sufficient solution found:** the current answer satisfies the contract and needs no information from the remaining elements to conclude.
- **All remaining candidates eliminated:** an invariant, upper/lower bound, ordering, or monotonicity condition proves that all unprocessed elements cannot alter the answer.

If at least one such proof cannot be demonstrated, "stopping when it looks like no answer remains" is just guesswork.

## 9. Complete Java 17+: counting comparisons and early stopping

The program uses a `record` (supported in Java 17) to return both the **found index** and the **number of element-to-key comparisons**. The counter does not include loop conditions, object creation, assignments, or printing results.

- `firstAnywhere`: arbitrary array, finds the first position.
- `firstSortedAscending`: nondecreasing array, finds the first position and stops if a value is already greater than target.
- `lastSortedAscending`: nondecreasing array, finds the last position by scanning from the right.
- All three methods accept an empty array and return `index = -1` if not found.
- The two methods with `Sorted` in their names **require the input data to be sorted nondecreasingly**; they do not sort it or verify orderedness themselves.

Save the file **`LinearSearchEarlyStop.java`**:

~~~java
public final class LinearSearchEarlyStop {
    record Result(int index, int comparisons) {}

    static Result firstAnywhere(int[] a, int target) {
        int comparisons = 0;
        for (int i = 0; i < a.length; i++) {
            comparisons++;
            if (a[i] == target) {
                return new Result(i, comparisons);
            }
        }
        return new Result(-1, comparisons);
    }

    static Result firstSortedAscending(int[] a, int target) {
        int comparisons = 0;
        for (int i = 0; i < a.length; i++) {
            int value = a[i];
            comparisons++;

            if (value == target) {
                return new Result(i, comparisons);
            }
            if (value > target) {
                break;
            }
        }
        return new Result(-1, comparisons);
    }

    static Result lastSortedAscending(int[] a, int target) {
        int comparisons = 0;
        for (int i = a.length - 1; i >= 0; i--) {
            int value = a[i];
            comparisons++;

            if (value == target) {
                return new Result(i, comparisons);
            }
            if (value < target) {
                break;
            }
        }
        return new Result(-1, comparisons);
    }

    private static void show(String label, Result result) {
        System.out.printf(
                "%s: index=%d, comparisons=%d%n",
                label, result.index(), result.comparisons());
    }

    public static void main(String[] args) {
        int[] unsorted = {8, 3, 9, 3, 6};
        int[] sorted = {1, 3, 3, 3, 6, 8};

        show("Unsorted first 3", firstAnywhere(unsorted, 3));
        show("Unsorted missing 7", firstAnywhere(unsorted, 7));
        show("Sorted first 3", firstSortedAscending(sorted, 3));
        show("Sorted missing 4", firstSortedAscending(sorted, 4));
        show("Sorted missing 0", firstSortedAscending(sorted, 0));
        show("Sorted last 3", lastSortedAscending(sorted, 3));
        show("Sorted last missing 4", lastSortedAscending(sorted, 4));
        show("Empty array", firstAnywhere(new int[0], 3));
    }
}
~~~

Compile and run:

~~~bash
javac LinearSearchEarlyStop.java
java LinearSearchEarlyStop
~~~

Exact output:

~~~text
Unsorted first 3: index=1, comparisons=2
Unsorted missing 7: index=-1, comparisons=5
Sorted first 3: index=1, comparisons=2
Sorted missing 4: index=-1, comparisons=5
Sorted missing 0: index=-1, comparisons=1
Sorted last 3: index=3, comparisons=3
Sorted last missing 4: index=-1, comparisons=3
Empty array: index=-1, comparisons=0
~~~

**Manual check:**

- `unsorted=[8,3,9,3,6]`: first encounters 3 at index 1 after 2 checks; 7 is absent so 5 checks are needed.
- `sorted=[1,3,3,3,6,8]`: target 4 causes left scan to check 1, 3, 3, 3, 6 and stop, i.e., 5 checks; no need to inspect 8. Target 0 stops immediately at 1 after 1 check.
- Finding the last occurrence of 3 by right scan: checks 8, 6, 3; returns index 3 after 3 checks.
- Finding the last occurrence of 4 by right scan: checks 8, 6, 3; encounters 3 < 4 and stops, returning -1 after 3 checks.
- Empty array does not execute the loop body, returning -1 with 0 key comparisons.

**Analysis:** every method uses O(1) auxiliary space and has O(n) worst-case time, since each element is checked at most once. Early stopping reduces the number of comparisons on suitable inputs but does not eliminate the linear worst case.

## 10. Searching on `List`, strings, and non-`int` elements

The linear algorithm pattern applies to many data types, but **the cost of a single access or comparison can differ**.

### 10.1. Arrays and `ArrayList`

For `int[]` or `ArrayList<E>`, access by a valid index is considered O(1). The loop `for (int i = 0; i < n; i++)` with `a[i]`/`list.get(i)` can therefore achieve O(n) time if each comparison is O(1).

`ArrayList.contains(x)` or `indexOf(x)` performs equality-based search; the worst case is O(n). `indexOf` returns the first index or -1. If you need to define a custom order-based stopping condition with a suitable sorted guarantee, an explicit scan loop makes it easier to prove the behavior.

### 10.2. `LinkedList` and `Iterable`

`LinkedList.get(i)` locates a node by position, which can take O(n) per call. Calling `get(i)` inside a loop from `i=0` to `n-1` can push the total cost up to **Θ(n²)**. For linear traversal, use an iterator or a `for-each` loop:

~~~java
int index = 0;
for (Integer value : values) {
    if (value != null && value.intValue() == target) {
        return index;
    }
    index++;
}
return -1;
~~~

This is an illustrative snippet inside a **method with parameters `Iterable<Integer> values` and `int target`**, returning `int`; it is not a standalone class. With `LinkedList` and constant-time comparisons, iterator traversal takes O(n) in the worst case.

If you want order-based early stopping for `LinkedList`, you can still scan with an iterator and stop when the value passes the threshold. However, linked structures lack O(1) random access, so the advantage of index-based binary search on arrays does not carry over automatically.

### 10.3. `String` and objects

For a `String[]` array, `a[i].equals(target)` may have to compare many characters; if the maximum string length is L, one equality check can take O(L) in the worst case, leading to O(nL) time to scan n strings. Additionally, if elements can be `null`, you must check for null or use an appropriate null-safe comparison.

For object data with a `Comparator`, the order used for sorting and the order used for early stopping must **match the same comparator**. If the comparator treats two keys as equivalent while `equals` distinguishes them, you must define clearly what counts as "found"; do not assume the two relations are identical.

For `String`, the count of "characters" can be measured in UTF-16 code units, code points, or grapheme clusters; the choice of comparison and its cost must match practical requirements.

## 11. Should we sort first in order to stop early?

If the array is initially unsorted, sorting it enables order-based early elimination, but you must account for **the cost and mutation of data**:

- Sorting an `int[]` array with a standard comparison sort can take O(n log n) time; `Arrays.sort(int[])` provides a standard sorting implementation, though exact cost depends on the algorithm and data distribution. Do not omit the sorting step when comparing total cost.
- After sorting, element positions have changed, so **an index found in the sorted array is no longer the original index**. If the problem requires original indices, you must maintain a mapping or choose another approach.
- For **a single search**, an O(n) linear scan is usually simpler than sorting first and then searching.
- For **many queries on a sorted array that supports random access**, binary search has an O(log n) worst-case bound for determining key presence/absence. If you need first/last with duplicates, use lower bound/upper bound variants with boundary-condition proofs.
- If only a single pass over streaming data is needed, linear search can process each element as it arrives without holding the whole array or sorting beforehand.

Linear search with order-based early stopping can still be useful for small sequences, sequentially traversed data, or when matching elements are likely near the front. However, **it does not replace the asymptotic advantage of binary search** when data is stored for random access and already sorted.

## 12. Predicate search and the boundary of early stopping

In many problems, the goal is not finding a number equal to target, but finding **the first element satisfying predicate P(x)**, for example:

- The first employee with an evaluation score above a threshold.
- The first transaction with a valid status.
- The first element with an even value.
- The first event satisfying a time condition.

If the goal is the **first index**, we can scan from the left and return as soon as P(a[i]) is true, **without needing P to be monotonic**.

However, if we want to stop and conclude "no element after this will satisfy P", an independent proof is required. For instance, if a sequence is sorted nondecreasingly by value and the predicate is "`a[i] == target`", when `a[i] > target` no subsequent element can satisfy it. Conversely, for the predicate "a[i] is even", encountering an odd number in an ascending array does **not** mean subsequent numbers are also odd. Never stop based on a non-monotonic signal.

In general terms: suppose at step i the remaining candidate set is S. You may discard all of S only if an invariant/bound guarantees **no element in S can change the required result**. This is the foundation of more complex pruning techniques, but in linear search the reason for elimination must be stated explicitly.

## 13. Boundary tests and counterexamples for stopping conditions

| Case | Array and target | Result to verify |
|---|---|---|
| Empty sequence | `[], target=5` | Returns -1, 0 comparisons |
| Single matching element | `[5], target=5` | Returns 0 |
| Single non-matching element | `[5], target=3` | Returns -1 |
| Match at start | `[3,8,2], target=3` | First is index 0, stops after 1 check |
| Match at end | `[8,2,3], target=3` | First is index 2, must inspect whole array |
| Multiple duplicates | `[3,2,3,3], target=3` | First 0, last 3 |
| Not found | `[1,4,7], target=5` | Returns -1 |
| Ascending, target smaller than start | `[2,5,8], target=1` | Can stop after 1 check |
| Ascending, target between two values | `[2,5,8], target=6` | Can stop at value 8 |
| Ascending, target larger than all | `[2,5,8], target=10` | Checks all 3 elements, returns -1 |
| Descending | `[9,6,4], target=5` | Can stop upon seeing 4 < 5 |
| Counterexample to sorted assumption | `[10,2,7,3], target=3` | Unsorted scan must return 3; must not stop at 10 |
| Negative numbers and zero | `[-7,-2,0,3], target=-2` | Found at index 1; normal comparison |
| Last occurrence on ascending array | `[1,3,3,3,6], target=3` | Returns index 3, not 1 |

For small sequences, you can cross-check against a reference solution: scan the entire array to obtain first/last indices and count all matching values. For early-stopping variants **valid only on sorted sequences**, generate random arrays and **sort them before testing**. Also include an unsorted counterexample so readers clearly understand the precondition.

## 14. Common mistakes

1. **Stopping when `a[i] > target` on an unsorted array:** cannot eliminate the rest. Only use when nondecreasing order matching the comparison is guaranteed.
2. **Returning at the first match when the problem asks for "last" or "all":** there may be other elements in the answer. Choose the traversal direction or keep updating the result.
3. **Replacing `>` with `>=` before checking equality:** misses target when they are equal.
4. **Confusing 0-based and 1-based indexing:** with Java arrays, the first position is 0 and the not-found sentinel is usually -1; convert the output according to the problem contract.
5. **Forgetting empty arrays:** the loop does not run, and the algorithm must return the proper not-found value without reading `a[0]`.
6. **Assuming early stopping makes worst-case O(1):** it may still have to read all n elements, so worst-case is Θ(n).
7. **Forgetting the cost per comparison:** objects, long strings, or complex comparators can make each step more expensive than O(1).
8. **Calling `linkedList.get(i)` inside an index loop:** node traversal cost can make total search time O(n²); use an iterator for sequential traversal.
9. **Sorting and forgetting original indices:** sorting can change element positions; use a mapping or search directly if original indices are required.
10. **Data mutates while still trusting old order:** if updates break the sorted invariant, order-based stopping conditions become invalid.
11. **Inconsistent equality and ordering comparisons:** `equals` and an object's `Comparator` may not be consistent; use the exact same search criterion.
12. **Confusing "no seen element matches" with "no element matches":** before reaching the end or eliminating the remainder, concluding absence lacks proof.

## 15. Checklist before finalizing the algorithm

- **What result must be returned?** Existence, first, last, any position, count, or list all?
- **What is guaranteed about the data domain?** Unsorted, nondecreasing, nonincreasing, duplicates allowed, or mutable?
- **Does the traversal direction match the goal?** Scan left for first, scan right for last if accessible?
- **At the stopping point, is the answer already good enough?** Or could the remaining part still change it?
- **If stopping because a value passes a threshold, is there an invariant proving all remaining elements are also eliminated?**
- **Does the comparison have the same semantics as the sort order?** How are `null` values or object types handled?
- **Does the cost analysis include element access and comparisons?** Have best case, worst case, and average-case assumptions been distinguished?
- **Have you tested empty arrays, multiple duplicates, boundary targets, absent targets, and an unsorted counterexample?**

**Key takeaway:** linear search guarantees results by traversing in order and checking every candidate. **Early stopping is valid** when an answer fully satisfying the goal has already been obtained **or** there is a rigorous proof that the remainder cannot contain the desired answer. The distinction between these two situations determines both correctness and the comparison count of the algorithm.