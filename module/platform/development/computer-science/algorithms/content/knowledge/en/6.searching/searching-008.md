# Searching with a Monotonic Predicate

## 1. Problem: finding the boundary of a true/false condition

Binary search is often introduced as finding a value in a sorted array. A more general view is **finding the boundary position where a Boolean condition (predicate) switches from false to true**, or from true to false, over an ordered domain. The condition that answers "does this candidate satisfy the requirement?" is called a **predicate P(x)**.

For example, with the sorted sequence a = [1, 3, 3, 5, 8], the predicate "a[i] ≥ 4" produces a sequence of results by index i:

~~~text
i:           0      1      2      3      4
a[i]:        1      3      3      5      8
P(i):       false  false  false   true   true
                                 ^
                         first true index = 3
~~~

We do not need to know the concrete value at every index; instead we exploit the fact that **once P becomes true, every subsequent position is also true**. This is monotonicity, allowing us to discard half of the search domain after each predicate evaluation.

This mindset also applies to optimization problems: finding the minimum ship capacity to deliver cargo within D days, finding the minimum time to produce enough items, finding the smallest threshold meeting a requirement, or finding the largest feasible value. We do not necessarily hold a Boolean array; we can **compute P(x) on demand** using a check function.

## 2. Defining monotonicity and the search domain

Suppose a finite candidate domain is ordered as x0 < x1 < ... < x(n-1). A predicate of shape **false then true** is monotonically nondecreasing if:

- For all i < j, if P(xi) is true then P(xj) is also true.
- Equivalently, if P(xj) is false then all i < j are also false.
- The result sequence can only have the shape F...F T...T, including all-F or all-T.

In this case we typically seek the **first candidate satisfying P**, also called first true or lower boundary.

Another shape is **true then false**, monotonically nonincreasing: T...T F...F. Then we typically seek the **last candidate still satisfying P** (last true), or switch to the negated predicate !P to search for first true. The two shapes have opposite directions; never blindly reuse one boundary-update rule for both.

| Sequence of P(x) as x increases | Monotonic in one direction? | Appropriate question |
| --- | --- | --- |
| F F F T T T | Yes, false → true | First true |
| T T T F F | Yes, true → false | Last true |
| F F F F | Yes, false → true (no true) | Return not-found sentinel |
| T T T T | Yes, false → true (all positions true) | First true is the first position |
| F T F T | No | Direct binary boundary search does not apply |
| T F T | No | Direct binary boundary search does not apply |

**Crucial condition:** the candidate domain must be ordered and the predicate must be monotonic **over that exact domain**. Not every function returning true/false is monotonic. For example, "x is prime" does not switch in one direction as x grows; applying binary search directly to this predicate is invalid.

State the domain clearly to avoid false conclusions. The predicate P(x) = (x² ≥ 50) is monotonic false → true on **nonnegative integers**, yet does not have that shape across all negative and positive integers. For an array, a[i] ≥ target is monotonic in i only if a is sorted nondecreasingly.

## 3. Standard firstTrue template on indices [0, n)

Use the **half-open interval [lo, hi)** for unclassified indices. Initially lo = 0, hi = n; **n is a sentinel position outside the array**, indicating "no true element exists". The function never reads a[n].

Pseudocode:

~~~text
firstTrue(n, P):
    lo = 0
    hi = n
    while lo < hi:
        mid = lo + (hi - lo) / 2  // integer division rounding down
        if P(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo
~~~

Meaning of the two branches:

- If P(mid) is **true**, mid might be the answer; all positions larger than mid need no further inspection because they cannot be the first true. Keep mid by setting hi = mid.
- If P(mid) is **false**, by monotonicity all indices ≤ mid are also false, so discard them via lo = mid + 1.
- When lo = hi, the entire unknown region is eliminated, and the boundary is lo.

The function returns an index in [0,n]. If it equals n, **no element satisfies P**; the caller must handle this case before accessing the array.

### Invariant and correctness proof

The loop invariant can be stated as:

1. For every index i < lo, P(i) = false.
2. For every index i ≥ hi with i < n, P(i) = true.
3. If first true exists in [0,n), that position lies in [lo,hi]; if none exists, the sentinel boundary is n.

Initially lo=0, hi=n, so (1) and (2) hold trivially because the corresponding index sets are empty. Each check P(mid) combined with monotonicity discards one half validly while preserving the invariant. Since mid lies in [lo,hi) when lo<hi, each step **strictly decreases** hi-lo; the algorithm terminates. When lo=hi, no unclassified indices remain, so lo is the sought boundary.

Each iteration evaluates P once and roughly halves the search interval: **O(log(n+1)) predicate evaluations**, O(1) auxiliary space. If one call to P takes T_P time, total cost is O(T_P × log(n+1)); never assume O(log n) total time when P itself costs O(n).

### Concrete trace

Given a = [1,3,3,5,8] and P(i) = (a[i] ≥ 4):

| Step | lo before | hi before | mid | P(mid) | Update |
| --- | ---: | ---: | ---: | --- | --- |
| 1 | 0 | 5 | 2 | false (3 < 4) | lo = 3 |
| 2 | 3 | 5 | 4 | true (8 ≥ 4) | hi = 4 |
| 3 | 3 | 4 | 3 | true (5 ≥ 4) | hi = 3 |

Ends at lo=hi=3, the exact first index with a[i] ≥ 4. If all elements are smaller than 4, the function returns n; if all qualify, it returns 0.

## 4. Lower bound, upper bound, and duplicate cases

On an array a sorted **nondecreasingly**:

- **Lower bound of target:** first index i where a[i] ≥ target. Predicate P(i) = (a[i] ≥ target).
- **Upper bound of target:** first index i where a[i] > target. Predicate P(i) = (a[i] > target).
- **Occurrence count of target:** upperBound(target) - lowerBound(target).
- **Last occurrence index of target:** upperBound(target) - 1, valid only when target actually exists; verify at lowerBound or check the element at the resulting index.
- **Check if target exists:** set i=lowerBound(target), then check i<n and a[i]==target.

With a=[1,3,3,5,8], lowerBound(3)=1 and upperBound(3)=3; count of 3 is 2. LowerBound(10)=5=n, indicating no value ≥10. LowerBound(1)=0. For an empty array, both lowerBound and upperBound return 0, though a[0] must not be read.

Unlike a binary search seeking **any** element equal to target, lower/upper bound have unambiguous semantics with duplicates. This is also why ≥ or > is used as needed rather than hardcoding one comparison branch for every problem.

If the array is unsorted, the sequence P(i) is not necessarily monotonic: e.g., a=[3,1,4] and P(i)=(a[i]≥3) yields T,F,T. Binary boundary search could discard the true answer. Sort the data if allowed, preserve original indices if needed, or choose another algorithm.

## 5. Reverse shape: finding last true

If P(x) has the shape T...T F...F, define Q(x)=!P(x), which then has shape F...F T...T. Find `firstTrue` of Q, then subtract 1 to get **last true** of P.

For index domain 0..n-1:

~~~text
firstFalse = firstTrue(n, i -> !P(i))
lastTrue = firstFalse - 1
~~~

A `lastTrue = -1` value means no position is true. If all positions are true, firstFalse=n and lastTrue=n-1. For n=0, `lastTrue=-1` likewise means "none exists".

For example, in an ascending array, the predicate P(i)=(a[i] ≤ target) is true then false. The last true of P is the last index with value ≤ target. Transforming via negation avoids memorizing a separate lo/hi update template, though it is valid only if the monotonicity direction is genuinely proven.

## 6. Binary search on the answer

Not every problem comes with an array of indices. In many optimization problems, we have an **integer candidate answer x** and a feasibility check function P(x):

- "Can the task finish in **at most x time units**?" If possible with x, then it is also possible with larger times. P has shape F...T, seeking the smallest x.
- "Can we achieve **at least x points** within the resource limit?" If x points are achievable, every lower score threshold is also achievable. P has shape T...F, seeking the largest x.
- "Can jobs be partitioned so the **maximum load does not exceed x**?" Increasing x only relaxes the constraint, so P has shape F...T.

Core workflow:

1. Identify the answer variable x, integer candidate domain [L,R], and feasibility question P(x).
2. **Prove monotonicity** from problem constraints, not by inspecting a couple of examples.
3. Find two valid bounds. For false → true minimization, you should know a feasible upper bound R upfront; L is a mathematical lower bound on all answers.
4. Write P(x) accurately, covering edge cases and invalid inputs.
5. Use binary search to narrow bounds; verify that the final result satisfies P and, if a previous candidate exists, that it fails P.

**Do not infer monotonicity merely because an optimal answer is sought.** For instance, "total equals exactly x" may be true only at one or a few values of x; it does not have shape F...T over a general domain. Direct binary boundary search there is wrong.

## 7. Example: minimum capacity to ship packages within D days

Given n packages with positive weights w[0..n-1], to be shipped **in the given order**, without splitting a package, in **at most D days**; each day's total weight cannot exceed capacity C. Goal: find the **smallest C** allowing all packages to be shipped.

Example:

~~~text
weights = [3, 2, 2, 4, 1, 4]
days = 3

C = 5: [3,2] | [2] | [4,1] | [4] => 4 days, insufficient
C = 6: [3,2] | [2,4] | [1,4]     => 3 days, feasible
answer: 6
~~~

### Choosing the answer domain

- **Lower bound L = max(w):** every package must fit whole into a single day, so any C smaller than the heaviest package is definitely infeasible.
- **Upper bound R = sum(w):** all packages can be shipped in one day, so this is guaranteed feasible for D≥1.
- Hence the answer lies in integers [max(w), sum(w)], provided n>0, all weights are positive, and D≥1.

### Defining predicate P(C)

P(C) = true if and only if the sequence can be split into at most D contiguous segments, each with total weight ≤ C. Check this with a greedy strategy:

- Start day 1 with load 0.
- Read packages in order. If space remains, add the package to the current day.
- If adding it would exceed C, open a new day and put the package into that day.
- If days needed > D return false, otherwise return true.

For fixed C, packing as many packages as possible into each day **minimizes the number of days** needed. Shifting a day boundary earlier cannot let you pack more packages across the remaining days. Thus, if greedy needs more than D days, no ordered partitioning satisfies D days at capacity C.

**Monotonicity proof:** if a partitioning is feasible with C, that exact partitioning is also feasible with any C' ≥ C, because raising capacity never overflows any day. Therefore P(C) has shape false → true.

### Binary search on closed integer bounds [L,R]

Once R is known feasible, we can use:

~~~text
lo = max(weights)
hi = sum(weights)
while lo < hi:
    mid = lo + (hi - lo) / 2
    if feasible(mid):
        hi = mid       // mid could be the answer
    else:
        lo = mid + 1   // mid is too small
return lo
~~~

The invariant here is that the optimal answer always lies in [lo,hi] and hi is feasible. If mid is feasible, we can lower the upper bound to mid; if mid is infeasible, all values ≤mid are also infeasible, so we raise the lower bound. The interval strictly shrinks, and the final result is both feasible and minimal.

In the example: L=4, R=16. Trials in order are C=10 (true), C=7 (true), C=5 (false), C=6 (true); the algorithm returns 6.

## 8. Java 17+: two runnable binary search variants

The program below demonstrates both **first true on an index array** and **minimum shipping capacity on integer answers**. All print statements are independent of Map iteration order or locale settings.

Save the code to **`MonotonePredicateSearchDemo.java`**:

~~~java
import java.util.Objects;
import java.util.function.IntPredicate;

public class MonotonePredicateSearchDemo {
    // Requires: predicate over indices 0..length-1 has shape false...true.
    // Returns length if no true position exists.
    static int firstTrue(int length, IntPredicate predicate) {
        if (length < 0) {
            throw new IllegalArgumentException("length must be nonnegative");
        }
        Objects.requireNonNull(predicate, "predicate");

        int lo = 0;
        int hi = length; // Sentinel, never calls predicate.test(length)
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (predicate.test(mid)) {
                hi = mid;
            } else {
                lo = mid + 1;
            }
        }
        return lo;
    }

    // Only for validated weights: non-empty, each weight > 0,
    // days >= 1. Sequence and package order are preserved.
    private static boolean canShip(int[] weights, int days, long capacity) {
        int daysUsed = 1;
        long load = 0;

        for (int weight : weights) {
            if (weight > capacity) {
                return false;
            }
            if (load + weight > capacity) {
                daysUsed++;
                if (daysUsed > days) {
                    return false;
                }
                load = weight;
            } else {
                load += weight;
            }
        }
        return true;
    }

    static long minimumCapacity(int[] weights, int days) {
        if (weights == null || weights.length == 0) {
            throw new IllegalArgumentException("weights must not be empty");
        }
        if (days <= 0) {
            throw new IllegalArgumentException("days must be positive");
        }

        long lo = 0;
        long hi = 0;
        for (int weight : weights) {
            if (weight <= 0) {
                throw new IllegalArgumentException("weights must be positive");
            }
            lo = Math.max(lo, weight);
            hi += weight;
        }

        while (lo < hi) {
            long mid = lo + (hi - lo) / 2;
            if (canShip(weights, days, mid)) {
                hi = mid;
            } else {
                lo = mid + 1;
            }
        }
        return lo;
    }

    public static void main(String[] args) {
        int[] sorted = {1, 3, 3, 5, 8};

        System.out.println("first >= 3: " +
                firstTrue(sorted.length, i -> sorted[i] >= 3));
        System.out.println("first > 3: " +
                firstTrue(sorted.length, i -> sorted[i] > 3));
        System.out.println("first >= 10: " +
                firstTrue(sorted.length, i -> sorted[i] >= 10));
        System.out.println("last <= 3: " +
                (firstTrue(sorted.length, i -> sorted[i] > 3) - 1));
        System.out.println("all true: " + firstTrue(5, i -> true));
        System.out.println("all false: " + firstTrue(5, i -> false));
        System.out.println("empty: " + firstTrue(0, i -> true));

        int[] weights = {3, 2, 2, 4, 1, 4};
        System.out.println("capacity 5 feasible: " +
                canShip(weights, 3, 5));
        System.out.println("capacity 6 feasible: " +
                canShip(weights, 3, 6));
        System.out.println("minimum capacity: " +
                minimumCapacity(weights, 3));
    }
}
~~~

Compile and run with JDK 17 or newer in the directory containing the file:

~~~bash
javac MonotonePredicateSearchDemo.java
java MonotonePredicateSearchDemo
~~~

**Exact expected stdout:**

~~~text
first >= 3: 1
first > 3: 3
first >= 10: 5
last <= 3: 2
all true: 0
all false: 5
empty: 0
capacity 5 feasible: false
capacity 6 feasible: true
minimum capacity: 6
~~~

### Code design explanation

- `firstTrue` only checks indices from 0 to `length-1`; `length` is a sentinel **never passed into `predicate`**. With `length=0`, the loop does not run and the result is 0.
- Both lower bound (`≥`) and upper bound (`>`) are expressed with the exact same binary search template. No two separate algorithm implementations are needed; only the predicate definition differs.
- Capacity uses `long` to hold total weight; if `weights` is a positive `int` array of valid Java length, the theoretical sum fits in `long`. The difference `hi-lo` is also safe within these nonnegative bounds.
- `canShip` scans each package in O(n), opening a new day only when needed. It is called only after `minimumCapacity` validates inputs, except for the test calls in `main` which also use valid inputs.
- `minimumCapacity` computes bounds once in O(n), then checks P(C) in O(n) per binary search step; total O(n log(sum(weights)-max(weights)+1)) time and O(1) auxiliary space.
- Searching does not mutate `weights` or `sorted`. If a concrete daily schedule must be printed, run the greedy pass once more after finding the optimal capacity.

## 9. Other problems using monotonic predicates

### Arithmetic thresholds

Find the smallest nonnegative integer x such that x² ≥ 50. On x≥0, P(x) is false then true; the answer is 8 because 7²=49<50 and 8²=64≥50. When implementing with large integers, `int` multiplication x*x can overflow, making the predicate return wrong answers and breaking practical monotonicity in the program. Switch to `long` when guaranteed sufficient range or compare via controlled division.

### Minimum time to finish work

Suppose multiple machines run concurrently, machine j finishes one item every t[j] time units, and at least k items are needed. Set P(T): total items completed by or at time T is at least k. Since increasing T never reduces completed items, P has shape F...T. However, when summing Σ floor(T/t[j]), the sum can overflow; stop summing as soon as k is reached and choose a safe time bound. If a feasible upper bound is unknown, expand via **exponential search** until encountering true before binary searching, with overflow and maximum-domain checks.

### Maximizing a feasible threshold

Suppose P(x) returns true if at least x points are achievable within a fixed budget. If feasible at x, it is also feasible at every lower threshold. P has shape T...F; to find the **largest x satisfying P**, find `firstFalse` of P and take the candidate right before it. If using a closed integer interval, a dedicated `lastTrue` template usually picks the **upper midpoint** to avoid infinite loops; whichever template is chosen, prove the bounds and the nonexistence case.

## 10. Choosing bounds, numeric types, and stopping conditions

**Index domain [0,n):** the `firstTrue` method with sentinel n is natural because it returns n when no answer exists and avoids out-of-bounds array reads. Check `result < n` before reading `a[index]`.

**Closed integer domain [L,R]:** when seeking the minimum value satisfying P and R is known feasible, use `while(lo<hi)`, lower midpoint, `hi=mid` on true, `lo=mid+1` on false. The result is an actual value in the domain. If **no feasible upper bound is guaranteed**, the algorithm may return an infeasible value; handle the no-solution case beforehand.

**Avoiding overflow on midpoint:** instead of `(lo+hi)/2`, use `lo + (hi-lo)/2` when the difference does not overflow. In the Java examples, indices are nonnegative with `hi≤length`, and capacities lie in nonnegative `long` below `Long.MAX_VALUE`, so the difference is safe. For `long` domains spanning extreme negative and positive values, `hi-lo` itself can overflow; compute the midpoint and manage bounds with specialized overflow-safe arithmetic there.

**Do not mix wrong branches:** for first true, when mid is true you must keep mid, never `lo=mid+1`. When mid is false you must discard mid via `lo=mid+1`, never `lo=mid`. Wrong updates easily skip the boundary or loop forever, especially when `hi-lo=1`.

**Continuous values:** when x is a real number rather than an integer, you can stop when `hi-lo≤epsilon` or after a fixed number of iterations, though you must account for `double` precision errors and midpoint rounding onto an endpoint. Do not promise arbitrary precision when hitting representation limits. If the problem asks for an integer answer, prefer searching on the integer domain so no rounding error arises.

**Predicate must be stable:** P(x) should be deterministic and invariant across calls. If P depends on data mutated by another thread or random state, monotonicity can break mid-run. If evaluating P is expensive, even a small number of checks can result in significant runtime.

## 11. Common errors and how to spot them

| Error | Consequence | Fix |
| --- | --- | --- |
| Not proving monotonicity | Binary search can discard the wrong half | State P, prove true implies true in the required direction |
| Confusing false→true with true→false | Finds the wrong boundary | Pick first true, first false, or last true in the proper direction |
| Reading a[n] when not found | Out-of-bounds access | Treat n as sentinel, check index<n |
| Wrong upper bound when searching answer | No feasible candidate even though problem has a solution | Establish bound mathematically or expand carefully |
| Keeping mid on the wrong true/false branch | Skips answer or loops forever | Use invariant and prove strict interval shrinkage |
| Mid computed as (lo+hi)/2 | Potential integer overflow | Use overflow-safe formula within proven bounds |
| Feasible check gives wrong answer due to `int` | Breaks monotonicity or yields wrong result | Use `long` and guard addition/multiplication |
| Predicate uses a buggy check algorithm | Correct binary search still yields wrong answer | Independently prove correctness of the check function |
| Treating O(log n) as total runtime | Underestimates cost of P(x) | Multiply check count by cost per check |
| Ignoring empty / all-true / all-false data | Returns meaningless index | Specify sentinel, input contract, and boundary tests |

**Point to remember:** binary search is a technique for shrinking a candidate domain. It is valid only when **predicate evaluations together with ordering suffice to prove an entire half-domain holds no answer**. A midpoint formula is no substitute for the monotonicity argument.

## 12. Property-based testing and practice exercises

Instead of testing only a single input, verify these conditions when `firstTrue` returns i:

1. 0≤i≤n.
2. Every index j<i has P(j)=false.
3. If i<n then P(i)=true.
4. If i=n then every j<n is false.
5. For any Boolean sequence shaped F...T (including n=0), the result equals the count of leading false values.

When `minimumCapacity` returns C for valid input:

1. C≥max(weights) and C≤sum(weights).
2. `canShip(weights,D,C)=true`.
3. If C>max(weights), `canShip(weights,D,C-1)=false`.
4. If D increases, minimum capacity **cannot increase**; if a weight increases, minimum capacity **cannot decrease** with other conditions fixed.
5. The `weights` array is unchanged after execution.

Exercises:

1. With `a=[1,2,2,2,6,9]`, find `lowerBound(2)`, `upperBound(2)`, occurrence count of `2`, and first index ≥ 7. Prove why each query's predicate is monotonic.
2. Given predicate sequence by index `[F,F,F,T,T]`, fill in the table of `lo`, `hi`, `mid` after each iteration; how does the result change for all-F or all-T?
3. Find the smallest integer `x≥0` satisfying `x²≥1000`, avoiding overflow when evaluating P(x) over large integers.
4. With `weights=[5,1,2,4,3]` and `D=3`, set bounds and trace greedy for each C until finding the minimum capacity. Explain why reordering packages can change the answer.
5. Write `lastTrue(length,P)` for P shaped T...F by calling `firstTrue` on `!P`, then test on `n=0`, all-T, and all-F.
6. Find the **minimum time** for machines with cycle times `[2,3,7]` to produce at least 10 items. Define P(T), find a feasible upper bound, and prevent overflow when summing item counts.

**Final self-check:** when facing a new problem, answer in sequence: "What is the candidate domain?", "How is P(x) checked?", "Why is P monotonic?", "Am I finding first true or last true?", "Can there be no solution?", and only then write the loop. That is how to use binary search as a tool for reasoning about **the boundary of a monotonic predicate**, rather than memorizing comparison conditions mechanically.