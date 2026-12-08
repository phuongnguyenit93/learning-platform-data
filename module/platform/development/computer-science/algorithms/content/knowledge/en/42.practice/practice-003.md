# Combining Binary Search on the Answer with Feasibility Checks

**Binary search on the answer** is a pattern for solving optimization problems where computing the best value directly is hard, but checking a **candidate value x** is easy via a Yes/No question: **"Does a valid solution exist at threshold x?"**

After converting the optimization problem into a decision problem **F(x)**, we use **monotonicity** to discard half the candidate domain at each check. The hardest part usually lies not in the `while` loop, but in **proving the checker is sound and complete**, choosing bounds that enclose the answer, and avoiding overflow.

This lesson belongs to **Integrated Practice** with illustrative problems:

1. **Finding minimum capacity** to ship packages in order within D days.
2. **Finding minimum speed** to finish piles of work within H hours.
3. **Finding the maximum minimum distance** when choosing k points on a number line.
4. **Splitting an array into exactly k contiguous subarrays** to minimize the largest subarray sum.
5. **Finding the integer square root** by checking r²≤N without overflow.

All problems include examples, complexity analysis, contract bounds, and **standalone Java 17+ code**. The Java examples use **int[]** for input data and **long** for sums, distances, speeds, or capacities that may exceed `int` range.

## 1. From Optimization to a Decision Problem

Suppose we need to **minimize x**, where x is a resource threshold. Define:

**F(x)=true** if there is a valid plan using at most threshold x.

If a plan works at x, in many problems a plan also works at every x'≥x. Then:

~~~text
x increases: 0  1  2  3  4  5  6  7  8
F(x):        F  F  F  F  T  T  T  T  T
                        ^
                     first true
~~~

**Optimal answer = the first true position**.

For **maximize x** problems, x is typically a minimum quality level to achieve. Demanding a higher level is harder:

~~~text
x increases: 0  1  2  3  4  5  6  7  8
G(x):        T  T  T  T  T  F  F  F  F
                        ^
                     last true
~~~

**Optimal answer = the last true position**.

Do not confuse monotonicity of the **feasibility predicate** with the increase/decrease of an arbitrary objective function. What we binary search over is the **true/false transition boundary**.

## 2. Three Preconditions

For binary search on the answer to be correct, we must have:

**(1) Ordered, finitely bounded answer domain.** For example, capacity is a non-negative integer in [maxItem,sumAll].

**(2) Monotone predicate.** For first true, increasing x cannot turn true into false. For last true, increasing x cannot turn false into true.

**(3) Checker is both sound and complete.**

- **Sound:** returning true ⇒ a truly valid solution exists.
- **Complete:** a valid solution exists ⇒ the checker returns true.

A failing greedy checker **does not prove no other solution exists**, unless greedy has been proved complete.

### Why Must Both Directions Be Proved?

If the checker occasionally returns false even when another feasible plan exists, binary search will discard a range containing the real answer. If the checker returns true for an invalid plan, the algorithm can return a threshold that is too small or too large.

Therefore, you must **prove the checking algorithm**, not just the binary search loop.

## 3. Two Forms of Monotone Predicates

| Problem | What does F(x) mean? | As x increases | Search pattern |
| --- | --- | --- | --- |
| Shipping | Ship everything in ≤D days with capacity x | Easier | First true |
| Processing speed | Finish in ≤H hours at speed x | Easier | First true |
| Array splitting | Exists ≤k subarrays each with sum≤x | Easier | First true |
| Choosing k points | All consecutive gaps between chosen points ≥x | Harder | Last true |
| Integer square root | x²≤N | Harder | Last true |

A self-check before coding: write the sentence **"If F(x) is true, what is guaranteed to hold for F(x+1)?"**

- If F(x) true implies F(x+1) true ⇒ first true.
- If F(x+1) true implies F(x) true ⇒ last true.
- If neither direction can be proved ⇒ a different model/checker is needed.

## 4. First-True Pattern — Minimum Feasible Value

Suppose x lies in integer range **[lo,hi]** and **F(hi)=true**. The predicate transitions false→true.

~~~text
while lo < hi:
    mid = lo + floor((hi-lo)/2)

    if feasible(mid):
        hi = mid
    else:
        lo = mid + 1

return lo
~~~

### Invariant

**The optimal answer x* is always in [lo,hi].**

If F(mid)=true, mid may be the first true; keep mid via hi=mid.

If F(mid)=false, every x≤mid is also false; discard all of them via lo=mid+1.

### Why Does It Terminate?

When lo<hi, the left-biased midpoint satisfies **lo≤mid<hi**. Branch hi=mid decreases hi; branch lo=mid+1 increases lo. The interval length shrinks strictly.

Iteration count is **O(log(hi₀−lo₀+1))**.

### Special Notes

- **F(lo) can be true**; then the answer is lo, which is completely valid.
- **hi must definitely be feasible**. If hi is only a guess, the algorithm can return a wrong answer.
- Never use lo=mid in the false branch; if hi=lo+1 then mid=lo and the loop can run forever.
- Never use hi=mid−1 when mid is feasible, as that could discard the true answer mid.

## 5. Last-True Pattern — Maximum Feasible Value

Suppose F transitions true→false on **[lo,hi]** and **F(lo)=true**.

~~~text
while lo < hi:
    mid = lo + ceil((hi-lo)/2)

    if feasible(mid):
        lo = mid
    else:
        hi = mid - 1

return lo
~~~

For `long` bounds lo,hi in a domain where hi−lo+1 does not overflow:

~~~java
long mid = lo + (hi - lo + 1L) / 2L;
~~~

### Why Is a Right-Biased Midpoint Required?

When hi=lo+1, a left-biased midpoint equals lo. If F(lo)=true and you assign lo=mid, no progress is made.

A right-biased midpoint guarantees **mid>lo** whenever lo<hi.

### Invariant

**x*∈[lo,hi]**.

- F(mid)=true ⇒ keep mid and discard all smaller candidates.
- F(mid)=false ⇒ every x≥mid is infeasible, so discard mid too via hi=mid−1.

**F(lo)=true** is required for correctness; F(hi) may be true or false.

## 6. Choosing the Search Domain: The Most Important Work Before the Loop

You must justify both bounds.

**First true:**

- lo must be no larger than x*.
- hi must be no smaller than x*, and **hi must be feasible**.

**Last true:**

- lo must be no larger than x*, and **lo must be feasible**.
- hi must be no smaller than x*.

Do not habitually pick hi=1e9. Problems summing multiple `int` values can have answers exceeding 1e9 and even exceeding `Integer.MAX_VALUE`.

### Cases with No Solution

If the problem cannot guarantee a feasible bound, you can:

1. Use **exponential search** to double the bound until reaching the true region, while avoiding overflow and detecting impossibility.
2. Check existence conditions beforehand.
3. Return an `Optional`/defined sentinel value, or throw a contract exception.

Never assume binary search "will figure it out" when the entire domain is false.

## 7. Problem 1 — Shipping Packages in Order Within D Days

Given array **weights[0..n−1]** of **non-negative** weights, required to be shipped in order. Each day ships a contiguous prefix of remaining packages with total weight not exceeding **capacity C**.

Goal: find the **minimum C** to ship everything in **at most D days**, D≥1.

Example:

~~~text
weights = [1,2,3,4,5,6,7,8,9,10]
days = 5
answer = 15
~~~

Do not reorder `weights`, as that changes the meaning of shipping in order.

### Decision Question

For a given C:

**Can the array be partitioned into ≤D contiguous groups, each with sum≤C?**

An O(n) checker is fast enough to test candidate values of C via binary search.

## 8. Greedy Checker: Can We Ship with Capacity C?

Assuming C≥0:

~~~text
canShip(C):
    usedDays = 1
    load = 0

    for each weight:
        if weight > C:
            return false

        if load + weight > C:
            usedDays++
            load = weight
        else:
            load += weight

        if usedDays > D:
            return false

    return true
~~~

**Greedy packs the longest possible prefix into the current day**. Only when the next item does not fit does it start the next day.

### Soundness Proof

If the checker returns true, we just constructed a valid schedule partitioning the items into at most D contiguous groups with each sum ≤C, so a valid schedule indeed exists.

### Completeness Proof

Compare against any valid shipping schedule with capacity C:

- On day 1, greedy ships as many initial items as possible. Another schedule cannot ship more because the next item would exceed C.
- Suppose after t days greedy has shipped at least as many items as any other schedule; then on day t+1, greedy again takes the longest prefix of the remaining items.
- By induction, greedy uses no more days than any other schedule.

If greedy still needs >D days, **no valid schedule exists**. With non-negative weights and fixed order, the checker is complete.

## 9. Monotonicity, Bounds, and Trace for Shipping

If shipping succeeds with C, increasing capacity cannot invalidate the old schedule. Thus F(C) is false→true.

Lower bound:

**lo=max(weights)**, because one item cannot be split.

Upper bound:

**hi=sum(weights)**, because everything can be shipped in one day.

If the array is empty or all zeros, the demo code defines capacity=0 with D≥1.

For weights=[1..10], D=5:

| Step | lo | hi | mid | canShip(mid) | Next interval |
| ---: | ---: | ---: | ---: | :---: | --- |
| 1 | 10 | 55 | 32 | true | [10,32] |
| 2 | 10 | 32 | 21 | true | [10,21] |
| 3 | 10 | 21 | 15 | true | [10,15] |
| 4 | 10 | 15 | 12 | false | [13,15] |
| 5 | 13 | 15 | 14 | false | [15,15] |

**Answer 15**.

Two-sided certificate:

**canShip(14)=false**, **canShip(15)=true**.

By monotonicity and checker correctness, 15 is the minimum capacity.

## 10. Edge Cases and Large Numbers in Shipping

**D=1:** everything must ship in one day, capacity=sum(weights).

**D≥n>0:** each item can take its own day, capacity=max(weights).

**Zero-weight item:** does not increase load.

**All-zero array:** capacity=0 suffices.

**Empty array:** in the demo API, capacity=0; another system may define n=0 as invalid, which must be documented.

**Negative item:** outside the standard weight contract; the code rejects it.

**D≤0:** invalid.

**Sum exceeds int:** e.g., two `Integer.MAX_VALUE` items shipped on the same day:

**capacity=2147483647+2147483647=4294967294**.

Use `long` for sums, load, and result; **casting after `int` addition has already overflowed is too late**.

### Do Not Confuse Exact D with At Most D

The code uses **≤D**. If a problem requires exactly D non-empty days, you need n≥D and an argument that groups can be split; do not assume every input satisfies this.

## 11. Problem 2 — Minimum Speed to Finish in H Hours

Given n piles of work, each **piles[i]>0**. At integer speed r>0, the time to process pile i is:

**ceil(piles[i]/r)** hours.

Under this model, at most one pile is worked on per hour; leftover time within an hour cannot be used on the next pile.

Find the minimum r so that total processing hours **≤H**.

Example:

~~~text
piles = [3,6,7,11]
H = 8

r=3 -> 1+2+3+4=10 hours -> false
r=4 -> 1+2+2+3=8 hours  -> true

answer = 4
~~~

### Why Is H≥n a Precondition?

Each positive pile needs at least one hour, regardless of how large r is. If H<n, **no finite feasible speed exists**. The code rejects this input before binary search.

## 12. Speed Checker: Sum of Ceiling Divisions

Define:

**neededHours(r) = Σ ceil(pile/r)**.

**F(r)=(neededHours(r)≤H)**.

As r increases, each ceil(pile/r) is non-increasing, so F transitions false→true.

Bounds:

**lo=1**.

**hi=max(piles)**.

If r=max(piles), each pile takes exactly one hour, total n≤H, so the upper bound is guaranteed feasible.

### Avoiding Overflow

The common formula:

**ceil(a/b) = (a+b−1)/b**

risks overflow if a+b−1 is computed in `int`.

For **a>0,b>0**, use:

**ceil(a/b) = (a−1)/b+1**.

In Java:

~~~java
long hoursForPile = (pile - 1L) / rate + 1L;
~~~

In the checker, you can **return false early** as soon as neededHours>H, because remaining piles can only increase total hours.

### When Minimum Speed Is 1

If H is large enough to process all piles at speed 1, first true must immediately return 1. You do not need F(lo) to start false.

## 13. Problem 3 — Maximize the Minimum Distance

Given n integer positions on a line, select **k position entries** so that the smallest distance between chosen points is maximized.

This is the **aggressive cows / maximize minimum distance** model.

Assumptions:

**2≤k≤n**.

If k=1, there is no pair of points to define a minimum distance; the code rejects it rather than arbitrarily returning 0 or infinity.

Example:

~~~text
positions = [1,2,8,4,9]
sorted    = [1,2,4,8,9]
k = 3

Choose [1,4,8]:
gaps 3,4 -> minimum gap 3

answer = 3
~~~

Unlike the capacity problem, here a larger threshold d is harder to achieve.

## 14. Greedy Checker: Place k Points at Least d Apart

After sorting positions ascending:

1. Pick the first (smallest) position.
2. Scan left to right.
3. Pick the earliest position whose distance from the last chosen point is **≥d**.
4. Return true if at least k points are chosen.

~~~text
canPlace(d):
    count = 1
    last = first position

    for position in remaining positions:
        if position-last >= d:
            count++
            last = position
            if count >= k:
                return true

    return count >= k
~~~

### Exchange Proof

Consider any feasible placement of k points x₁≤...≤xₖ with gaps≥d.

Greedy picks g₁≤x₁. Suppose g_j≤x_j. Point x_{j+1} is at least d from g_j, since x_{j+1}−g_j ≥ x_{j+1}−x_j ≥d. Greedy picks the **earliest** valid position, so g_{j+1}≤x_{j+1}.

By induction, whenever a valid placement of k points exists, greedy also places k points. The checker is not only sound when true, but also complete when false.

### Monotonicity Direction

If k points can be placed with gap≥d, the same placement satisfies every d'≤d. Thus F(d) has the pattern:

**true,true,...,false**.

We need **last true**.

## 15. Bounds and Trace for the Distance Problem

Lower bound:

**lo=0**, guaranteed feasible because there are n≥k position entries.

Upper bound:

**hi=max(position)−min(position)**.

The minimum distance among k points cannot exceed the full coordinate span.

For positions=[1,2,4,8,9], k=3:

| Step | lo | hi | right-biased mid | canPlace(mid) | Next interval |
| ---: | ---: | ---: | ---: | :---: | --- |
| 1 | 0 | 8 | 4 | false | [0,3] |
| 2 | 0 | 3 | 2 | true | [2,3] |
| 3 | 2 | 3 | 3 | true | [3,3] |

**Answer 3**.

Certificate:

**canPlace(3)=true**, **canPlace(4)=false**.

### Duplicates Are Not Automatically Errors

Input:

~~~text
positions = [1,1,1]
k=3
answer=0
~~~

If entries are three selectable positions even at equal coordinates, d=0 is feasible. Do not automatically deduplicate, because that changes the candidate count.

If a real problem requires distinct coordinates, add validation per that contract.

### Distances Exceeding int

If two positions are **Integer.MIN_VALUE** and **Integer.MAX_VALUE**:

**span=4294967295**.

Use:

~~~java
long span = (long) sorted[n - 1] - sorted[0];
~~~

Cast **before** subtracting.

## 16. Problem 4 — Split into Exactly k Contiguous Subarrays

Given a **non-negative** array `a` of length n≥1 and k with 1≤k≤n.

Partition the array into **exactly k non-empty contiguous subarrays**, covering all of `a`, to:

**Minimize the largest subarray sum**.

Example:

~~~text
a=[7,2,5,10,8]
k=2

[7,2,5] | [10,8]
sum=14   | sum=18

largest sum=18
answer=18
~~~

### Converting to Feasibility

For threshold T, ask:

**Can `a` be split into ≤k contiguous groups, each with sum ≤T?**

We use **≤k** in the checker because greedy finds the **minimum number of groups**. When all a[i]≥0 and 1≤k≤n, if ≤k valid groups exist, any multi-element group can be **split further** into exactly k non-empty groups without increasing any group sum. Thus the ≤k predicate is equivalent to the existence of an exact k-partition in this model.

## 17. Greedy Checker and Bounds for Array Splitting

For T:

~~~text
canPartition(T):
    parts = 1
    running = 0

    for value in a:
        if value > T:
            return false

        if running + value > T:
            parts++
            running = value
        else:
            running += value

        if parts > k:
            return false

    return true
~~~

With non-negative elements and contiguity required, greedy packs the **longest prefix** into each group, thereby using the **fewest groups**.

Lower bound:

**lo=max(a)**.

Upper bound:

**hi=sum(a)**.

If T is feasible, any T'>T is also feasible: the predicate is false→true, find first true.

Example:

~~~text
a=[7,2,5,10,8], k=2

T=17: [7,2,5] | [10] | [8]
      needs 3 groups -> false

T=18: [7,2,5] | [10,8]
      needs 2 groups -> true

answer=18
~~~

## 18. Assumptions You Must Not Drop in Greedy Array Splitting

**Non-negativity:** If negative numbers exist, a group can temporarily exceed T and drop back when negative numbers follow. Greedy cutting immediately upon exceeding the threshold will fail.

For example, [10,−9] has sum 1≤5, yet a checker seeing 10>5 would return false. That is a different problem.

**Contiguity:** If arbitrary non-contiguous grouping is allowed, balancing group sums may require dynamic programming or harder methods.

**Exactly k non-empty:** If k>n, you cannot split into k groups each having at least one element. The code rejects it.

**No extra group-length limits:** If each group has minimum/maximum element count constraints, the "just split further" argument is no longer automatically valid.

The feasibility problem must be built from the **exact problem**, not merely from a similarly named model.

## 19. One Final Example: Integer Square Root

Given N≥0 of type `long`. Find the largest integer r such that:

**r²≤N**.

The predicate transitions true→false over r≥0, so use last true.

However:

~~~java
mid * mid <= value
~~~

can overflow `long` and yield a wrong answer.

For mid>0, this is equivalent to:

~~~java
mid <= value / mid
~~~

Use division to check.

### Finite Bounds

For N≤Long.MAX_VALUE:

**floor(sqrt(N))≤3037000499**.

We can set:

**lo=0**.

**hi=min(N,3037000499)**.

When N=0, the loop does not execute and returns 0. When N>0 and lo<hi, the right-biased midpoint is always ≥1 so `N/mid` is valid.

Examples:

~~~text
sqrtFloor(0)=0
sqrtFloor(15)=3
sqrtFloor(16)=4
sqrtFloor(Long.MAX_VALUE)=3037000499
~~~

### Certificate

The result r satisfies:

**r²≤N<(r+1)²**,

but if you multiply in `long` to verify near the upper limit, the check itself can overflow. Use `BigInteger` or integer division comparison to verify.

## 20. Complexity: Binary Search Multiplied by Checker Cost

Let:

- **U=hi−lo+1** be the number of integer candidates in the initial domain.
- **T_check(n)** be the time per predicate call.
- **T_pre(n)** be preprocessing time.

When monotonicity holds:

**T_total = T_pre(n)+O(T_check(n)·log U)**.

Examples:

| Problem | Preprocessing | Checker | Total |
| --- | --- | --- | --- |
| Shipping | O(n) for max/sum | O(n) | O(n log U) |
| Eating | O(n) for max | O(n) | O(n log maxPile) |
| Max gap | O(n log n) sort | O(n) | O(n log n+n log(span+1)) |
| Split array | O(n) for max/sum | O(n) | O(n log U) |
| Integer sqrt | O(1) | O(1) | O(log N) |

Space for these checkers is usually O(1) beyond input; max gap needs O(n) to clone/sort positions.

**Do not call total time O(log n)** just because the binary search loop runs O(log U) steps. Each step can scan n elements.

### Practical Iteration Count

Searching an interval of width 10¹² needs roughly 40 checks, but each check can take O(n). When n is large, the checker cost dominates.

### Reusing Preprocessing

In the gap problem, sort `positions` **once before binary search**, not inside every `canPlace` call. Sorting inside each checker call adds unnecessary cost.

## 21. A Generic Template—Without Hiding Semantics

You can write generic helpers accepting a `LongPredicate`:

~~~java
// Conceptual snippet, not the standalone program.
static long firstTrue(long lo, long hi,
                      LongPredicate f) {
    while (lo < hi) {
        long mid = lo + (hi - lo) / 2;
        if (f.test(mid)) {
            hi = mid;
        } else {
            lo = mid + 1;
        }
    }
    return lo;
}
~~~

However, **the caller must prove f(hi)=true and f is monotone**. A search library cannot verify feasibility bounds on its own.

In this lesson's Java program, the loop is written explicitly in each solver so readers can directly see the connection between the feasibility question and updating lo/hi.

### Why Not Always Use One Template?

A helper produces a syntactically clean boundary search, yet sometimes obscures:

- Feasible direction.
- Feasible boundary.
- Answer domain limits.
- Possibility of no solution.
- Whether the checker expects sorted data or original order.
- `int`/`long` type of differences.

While learning, designing each problem cleanly matters more than reusing a tiny `while` loop.

## 22. Controlling Overflow in Checkers and Bounds

**(1) Sum of ints:** summing multiple `int` values can exceed `Integer.MAX_VALUE`.

**(2) Midpoint:** use lo+(hi−lo)/2 if hi−lo does not overflow. Last true uses hi−lo+1, requiring a small enough range for the addition to be safe.

**(3) Gap:** cast to `long` before subtracting coordinates.

**(4) Ceil division:** use (p−1L)/r+1 instead of p+r−1 in `int`.

**(5) Squaring:** use r≤N/r (r>0) instead of r*r≤N when r*r can overflow.

**(6) Additions in checker:** use `long` for runningSum, hoursUsed, and capacity.

### `long` Is Not Unlimited

For problems with `long[]` inputs or out-of-memory streams with huge counts, sums can exceed `long`. Then checked arithmetic or `BigInteger` is required. Do not claim switching `int` to `long` eliminates all overflow.

### Proper Early Exit

In predicates summing non-negative quantities, returning false immediately upon exceeding the threshold both saves time and avoids unnecessary accumulation of huge numbers.

## 23. Why Input Validation Is Part of Correctness

A clear API should validate core preconditions:

- Shipping: days≥1, weights non-negative; n=0 is defined by the demo code as answer=0.
- Eating: at least one pile, each pile >0, H≥n.
- Gap: 2≤k≤n; duplicates are allowed because each input entry is a separate candidate choice.
- Split: n>0, 1≤k≤n, all a[i]≥0.
- Sqrt: N≥0.

On invalid input, **throwing `IllegalArgumentException`** is clearer than returning a meaningless "answer".

### Distinguishing Public Entrypoints from Helpers

A helper `canPlace` may assume `positions` is sorted and `k` is valid because its entrypoint prepares them. If exposed publicly to arbitrary callers, validate those preconditions separately. Never treat a checker running on out-of-contract input as a valid problem test.

### Checker Must See the Same Data Across Calls

If a predicate accidentally sorts, mutates, or removes elements from the input, subsequent checks may see a **different problem**. Theoretical monotonicity assumes fixed input, so code should keep input immutable throughout the search.

## 24. Standalone Java 17+: Four Optimization Problems and Integer Square Root

The program below implements **first true** for shipping, eating, and splitting; **last true** for gap and integer square root. Bounds and numeric types are clearly specified, without skipping empty/zero cases or extreme coordinates.

**Filename: BinaryAnswerFeasibilityDemo.java**

~~~java
import java.util.Arrays;
import java.util.Objects;

public class BinaryAnswerFeasibilityDemo {

    static long minShipCapacity(int[] weights, int days) {
        Objects.requireNonNull(weights, "weights");

        if (days < 1) {
            throw new IllegalArgumentException(
                    "days must be positive");
        }

        long low = 0L;
        long high = 0L;

        for (int weight : weights) {
            if (weight < 0) {
                throw new IllegalArgumentException(
                        "weights must be nonnegative");
            }

            low = Math.max(low, weight);
            high += weight;
        }

        while (low < high) {
            long mid = low + (high - low) / 2L;

            if (canShip(weights, days, mid)) {
                high = mid;
            } else {
                low = mid + 1L;
            }
        }

        return low;
    }

    // Assumes weights are nonnegative and days >= 1.
    static boolean canShip(
            int[] weights, int days, long capacity) {

        if (capacity < 0L || days < 1) {
            return false;
        }

        int usedDays = 1;
        long load = 0L;

        for (int weight : weights) {
            if (weight > capacity) {
                return false;
            }

            if (load + weight > capacity) {
                usedDays++;
                load = weight;
            } else {
                load += weight;
            }

            if (usedDays > days) {
                return false;
            }
        }

        return true;
    }

    static long minEatingSpeed(int[] piles, long hours) {
        Objects.requireNonNull(piles, "piles");

        if (piles.length == 0 || hours < piles.length) {
            throw new IllegalArgumentException(
                    "No feasible positive speed");
        }

        long low = 1L;
        long high = 1L;

        for (int pile : piles) {
            if (pile <= 0) {
                throw new IllegalArgumentException(
                        "Each pile must be positive");
            }

            high = Math.max(high, pile);
        }

        while (low < high) {
            long mid = low + (high - low) / 2L;

            if (canEat(piles, hours, mid)) {
                high = mid;
            } else {
                low = mid + 1L;
            }
        }

        return low;
    }

    // Assumes positive piles; rate is required positive.
    static boolean canEat(
            int[] piles, long hours, long rate) {

        if (rate <= 0L) {
            return false;
        }

        long needed = 0L;

        for (int pile : piles) {
            needed += (pile - 1L) / rate + 1L;

            if (needed > hours) {
                return false;
            }
        }

        return true;
    }

    static long maxMinDistance(int[] positions, int k) {
        Objects.requireNonNull(positions, "positions");

        if (k < 2 || k > positions.length) {
            throw new IllegalArgumentException(
                    "Require 2 <= k <= number of positions");
        }

        int[] sorted = positions.clone();
        Arrays.sort(sorted);

        long low = 0L;
        long high =
                (long) sorted[sorted.length - 1] - sorted[0];

        while (low < high) {
            long mid = low + (high - low + 1L) / 2L;

            if (canPlace(sorted, k, mid)) {
                low = mid;
            } else {
                high = mid - 1L;
            }
        }

        return low;
    }

    // Assumes sorted nondecreasing, 2<=k<=n.
    static boolean canPlace(
            int[] sorted, int k, long minimumGap) {

        if (minimumGap < 0L) {
            return false;
        }

        int placed = 1;
        long last = sorted[0];

        for (int i = 1; i < sorted.length; i++) {
            long position = sorted[i];

            if (position - last >= minimumGap) {
                placed++;
                last = position;

                if (placed >= k) {
                    return true;
                }
            }
        }

        return placed >= k;
    }

    static long minLargestPartSum(int[] values, int k) {
        Objects.requireNonNull(values, "values");

        if (values.length == 0
                || k < 1 || k > values.length) {
            throw new IllegalArgumentException(
                    "Require 1 <= k <= n, n > 0");
        }

        long low = 0L;
        long high = 0L;

        for (int value : values) {
            if (value < 0) {
                throw new IllegalArgumentException(
                        "Values must be nonnegative");
            }

            low = Math.max(low, value);
            high += value;
        }

        while (low < high) {
            long mid = low + (high - low) / 2L;

            if (canPartition(values, k, mid)) {
                high = mid;
            } else {
                low = mid + 1L;
            }
        }

        return low;
    }

    // Assumes nonnegative values and 1<=k<=n.
    static boolean canPartition(
            int[] values, int k, long capacity) {

        if (capacity < 0L || k < 1) {
            return false;
        }

        int usedParts = 1;
        long running = 0L;

        for (int value : values) {
            if (value > capacity) {
                return false;
            }

            if (running + value > capacity) {
                usedParts++;
                running = value;
            } else {
                running += value;
            }

            if (usedParts > k) {
                return false;
            }
        }

        return true;
    }

    static long floorSqrt(long value) {
        if (value < 0L) {
            throw new IllegalArgumentException(
                    "Square root requires nonnegative input");
        }

        long low = 0L;
        long high = Math.min(value, 3037000499L);

        while (low < high) {
            long mid = low + (high - low + 1L) / 2L;

            // mid>0 here; division avoids mid*mid overflow.
            if (mid <= value / mid) {
                low = mid;
            } else {
                high = mid - 1L;
            }
        }

        return low;
    }

    public static void main(String[] args) {

        int[] ship1 = {
                1,2,3,4,5,6,7,8,9,10
        };

        System.out.println("Ship example 1: "
                + minShipCapacity(ship1, 5));
        System.out.println("Ship example 2: "
                + minShipCapacity(
                        new int[] {3,2,2,4,1,4}, 3));
        System.out.println("Ship example 3: "
                + minShipCapacity(
                        new int[] {1,2,3,1,1}, 4));
        System.out.println("Ship all zeros: "
                + minShipCapacity(
                        new int[] {0,0,0}, 2));
        System.out.println("Ship large total: "
                + minShipCapacity(
                        new int[] {
                                Integer.MAX_VALUE,
                                Integer.MAX_VALUE
                        }, 1));
        System.out.println("Ship empty: "
                + minShipCapacity(new int[] {}, 4));
        System.out.println("Ship single: "
                + minShipCapacity(new int[] {5}, 7));

        System.out.println("Eating example 1: "
                + minEatingSpeed(
                        new int[] {3,6,7,11}, 8));
        System.out.println("Eating example 2: "
                + minEatingSpeed(
                        new int[] {30,11,23,4,20}, 5));
        System.out.println("Eating example 3: "
                + minEatingSpeed(
                        new int[] {30,11,23,4,20}, 6));
        System.out.println("Eating ones: "
                + minEatingSpeed(
                        new int[] {1,1,1}, 3));
        System.out.println("Eating int max: "
                + minEatingSpeed(
                        new int[] {Integer.MAX_VALUE}, 1));

        int[] stalls = {1,2,8,4,9};
        int[] original = stalls.clone();

        System.out.println("Distance example 1: "
                + maxMinDistance(stalls, 3));
        System.out.println("Distance example 2: "
                + maxMinDistance(
                        new int[] {1,2,4,8,9}, 2));
        System.out.println("Distance duplicates: "
                + maxMinDistance(
                        new int[] {1,1,1}, 3));
        System.out.println("Distance extremes: "
                + maxMinDistance(
                        new int[] {
                                Integer.MIN_VALUE,
                                Integer.MAX_VALUE
                        }, 2));
        System.out.println("Distance negatives: "
                + maxMinDistance(
                        new int[] {-5,-1,0,4,11}, 3));
        System.out.println("Gap input preserved: "
                + Arrays.equals(stalls, original));

        System.out.println("Split example 1: "
                + minLargestPartSum(
                        new int[] {7,2,5,10,8}, 2));
        System.out.println("Split example 2: "
                + minLargestPartSum(
                        new int[] {1,4,4}, 3));
        System.out.println("Split all zeros: "
                + minLargestPartSum(
                        new int[] {0,0,0}, 2));
        System.out.println("Split large total: "
                + minLargestPartSum(
                        new int[] {
                                Integer.MAX_VALUE,
                                Integer.MAX_VALUE
                        }, 1));
        System.out.println("Split single: "
                + minLargestPartSum(
                        new int[] {10}, 1));

        System.out.println("Ship boundary 14/15: "
                + canShip(ship1, 5, 14)
                + " -> " + canShip(ship1, 5, 15));
        System.out.println("Eating boundary 3/4: "
                + canEat(new int[] {3,6,7,11}, 8, 3)
                + " -> "
                + canEat(new int[] {3,6,7,11}, 8, 4));

        int[] sortedStalls = stalls.clone();
        Arrays.sort(sortedStalls);

        System.out.println("Distance boundary 3/4: "
                + canPlace(sortedStalls, 3, 3)
                + " -> " + canPlace(sortedStalls, 3, 4));

        int[] split = {7,2,5,10,8};
        System.out.println("Split boundary 17/18: "
                + canPartition(split, 2, 17)
                + " -> " + canPartition(split, 2, 18));

        System.out.println("Sqrt(0): " + floorSqrt(0));
        System.out.println("Sqrt(15): " + floorSqrt(15));
        System.out.println("Sqrt(16): " + floorSqrt(16));
        System.out.println("Sqrt(Long.MAX_VALUE): "
                + floorSqrt(Long.MAX_VALUE));

        boolean rejected = false;

        try {
            minLargestPartSum(new int[] {1,-1}, 1);
        } catch (IllegalArgumentException e) {
            rejected = true;
        }

        System.out.println("Negative split rejected: "
                + rejected);
    }
}
~~~

Compile/run with **JDK 17+**:

~~~bash
javac -encoding UTF-8 BinaryAnswerFeasibilityDemo.java
java BinaryAnswerFeasibilityDemo
~~~

**Sample output:**

~~~text
Ship example 1: 15
Ship example 2: 6
Ship example 3: 3
Ship all zeros: 0
Ship large total: 4294967294
Ship empty: 0
Ship single: 5
Eating example 1: 4
Eating example 2: 30
Eating example 3: 23
Eating ones: 1
Eating int max: 2147483647
Distance example 1: 3
Distance example 2: 8
Distance duplicates: 0
Distance extremes: 4294967295
Distance negatives: 7
Gap input preserved: true
Split example 1: 18
Split example 2: 4
Split all zeros: 0
Split large total: 4294967294
Split single: 10
Ship boundary 14/15: false -> true
Eating boundary 3/4: false -> true
Distance boundary 3/4: true -> false
Split boundary 17/18: false -> true
Sqrt(0): 0
Sqrt(15): 3
Sqrt(16): 4
Sqrt(Long.MAX_VALUE): 3037000499
Negative split rejected: true
~~~

### Reading the Code via Invariants

The three minimize functions use:

**left-biased mid**, true ⇒ hi=mid, false ⇒ lo=mid+1.

The two maximize functions use:

**right-biased mid**, true ⇒ lo=mid, false ⇒ hi=mid−1.

**canShip** and **canPartition** pack the longest possible contiguous prefix; they never reorder elements.

**canEat** sums ceiling divisions in `long` and stops early if exceeding H.

**canPlace** uses `long` distances, sorts a clone, and handles duplicate/negative coordinates.

**floorSqrt** avoids `mid*mid` multiplication that could overflow.

The boundary lines show that for first true, just below the answer is false and at the answer is true; for last true, at the answer is true and just above is false.

### Does the Program Validate All Helper Inputs?

The entrypoints `minShipCapacity`, `minEatingSpeed`, `maxMinDistance`, `minLargestPartSum`, and `floorSqrt` validate core preconditions. Checkers **canShip, canEat, canPlace, canPartition** assume inputs were prepared by a valid entrypoint. They are called directly in `main` with known valid inputs solely to print certificates.

If exposing helpers as public APIs, re-validate sortedness, k range, and input values; do not treat out-of-contract behavior as problem results.

## 25. Testing with Independent Brute-Force Oracles

A binary search program can return plausible-looking results even when the greedy checker is wrong. Therefore, you need a slow but **algorithmically independent** oracle to test small data.

### Shipping

Enumerate every way to place dividers between items. With n items there are n−1 gaps, each either cut or uncut, giving **2^(n−1)** partitions. Keep only those with ≤D groups, compute the maximum group sum of each, and take the minimum across all valid partitions.

This oracle is independent of the greedy checker.

### Eating

Try r=1..maxPile sequentially. For each speed r, compute total ceil(pile/r) directly. The first speed satisfying H is the answer.

### Max Gap

For small n, enumerate every combination of k indexes out of n positions. Sort the selected positions, compute the minimum gap between adjacent points, and take the **maximum** across all combinations.

Do not call `canPlace` to verify itself.

### Split Array

Enumerate every combination of **k−1 cut positions** among the n−1 gaps between elements. Compute each subarray sum, take the maximum per partition, and take the **minimum** across partitions.

### Integer Square Root

On small numbers try r=0,1,...; on large `long` values use **BigInteger** or an integer Newton oracle to verify r²≤N<(r+1)² without overflow.

**Run brute force only on small n**, because combination/partition counts grow exponentially. A slow oracle is fine in small unit tests.

## 26. Testing Monotonicity Separately

Testing only the final answer checks a single point; you should also verify the **true/false shape of the predicate**.

For first true:

~~~text
seenTrue = false
for x from lower to upper:
    if seenTrue and not F(x):
        FAIL
    if F(x):
        seenTrue = true
~~~

This allows false→true sequences while rejecting true→false.

For last true:

~~~text
seenFalse = false
for x from lower to upper:
    if seenFalse and F(x):
        FAIL
    if not F(x):
        seenFalse = true
~~~

### Post-Search Boundary Certificate

First true returns x*:

- **F(x*)=true**.
- If x*>lower bound, **F(x*−1)=false**.

Last true returns x*:

- **F(x*)=true**.
- If x*<upper bound, **F(x*+1)=false**.

Once the predicate is proved correct, bounds enclose the answer, and monotonicity holds, these checks confirm the exact boundary found.

### Why Random Tests Do Not Replace a Proof

A checker can be monotone across 1,000 random tests yet fail on a special case not generated. You need the greedy proof, domain validation, and oracles together to reduce risk.

## 27. Important Edge Cases

1. Shipping n=0: convention answer=0 with days≥1.
2. Shipping n=1: capacity equals the item.
3. Shipping D=1: capacity=sum.
4. Shipping D≥n: capacity=max.
5. Shipping all zeros: capacity=0.
6. Shipping negative weights: reject.
7. Shipping sum exceeds `int`: use `long`.
8. Eating n=0: reject.
9. Eating H<n: no finite speed exists.
10. Eating H=n: speed=maxPile.
11. Eating very large H: speed can be 1.
12. Eating pile=0 or negative: reject.
13. Eating pile `Integer.MAX_VALUE`: safe ceil division.
14. Gap k=1: min pair distance undefined, reject.
15. Gap k>n: reject.
16. Gap all equal positions: answer=0.
17. Gap k=2: can pick the two farthest endpoints.
18. Gap with negative positions and `int` extremes.
19. Gap unsorted input: sort a clone.
20. Split k=1: answer=sum.
21. Split k=n: answer=max.
22. Split all zeros: answer=0.
23. Split with negative numbers: reject.
24. Split n=0/k>n: reject.
25. First-true domain F(lo)=true: return lo.
26. Last-true domain F(hi)=true: return hi.
27. Search range has one candidate: loop does not run.
28. Predicate all false in domain: must not fake an answer.
29. Sqrt N=0,1 and perfect squares.
30. Sqrt `Long.MAX_VALUE`.
31. Input duplicates.
32. F(answer±1) on both sides.
33. Upper bound larger than `Integer.MAX_VALUE`.
34. Number of checks does not depend solely on n.
35. Checker does not mutate input across calls.
36. Out-of-contract cases must be rejected.

## 28. Common Mistakes in Binary Search on the Answer

1. **Not proving the predicate is monotone.**
2. **Confusing minimize with maximize and flipping update directions.**
3. **Left-biased midpoint in last true with lo=mid causing an infinite loop.**
4. **Right-biased midpoint lacking termination check or overflowing.**
5. **Setting hi=mid−1 when F(mid)=true in first true, discarding mid.**
6. **Setting lo=mid when F(mid)=false in first true, failing to discard mid.**
7. **Guessing hi arbitrarily without proving it feasible.**
8. **Returning a number even when no solution exists.**
9. **Mixing up larger capacity being easier with larger min distance being harder.**
10. **Greedy checker is sound but not complete.**
11. **Sorting shipping weights, altering the ordered problem.**
12. **Allowing item splitting when the checker assumes indivisible items.**
13. **Forgetting item>capacity, causing a false-positive true.**
14. **Using `int` for sum, capacity, or currentLoad and overflowing.**
15. **Koko using floor instead of ceil.**
16. **Koko using `pile+rate−1` in `int` which can overflow.**
17. **Koko allowing H<n even though every pile needs at least one hour.**
18. **Koko not stopping early when totalHours>H.**
19. **Max gap forgetting to sort positions.**
20. **Max gap subtracting two coordinates in `int`.**
21. **Max gap handling k=1 arbitrarily.**
22. **Deleting duplicates when entries are independently selectable.**
23. **Sorting caller's input in-place unexpectedly.**
24. **Split applying greedy to negative numbers.**
25. **Split allowing non-contiguous groups while using a contiguous checker.**
26. **Split failing to justify exact k vs. ≤k.**
27. **Split still searching when k>n.**
28. **Reporting O(log n) while forgetting O(n) checker cost.**
29. **Forgetting O(n log n) sorting preprocessing in max gap.**
30. **Not testing F(answer−1)/F(answer+1).**
31. **Oracle reusing the same greedy checker.**
32. **Testing only small numbers and skipping extreme int/long values.**
33. **Checker mutating input, making F inconsistent.**
34. **Using `mid*mid≤N` in `long`, causing overflow.**
35. **Dividing N/mid when mid=0.**
36. **Using sentinel hi+1 when hi=Long.MAX_VALUE, causing overflow.**
37. **Inconsistent time/speed units.**
38. **Wrong ≥/≤ sign in the predicate.**
39. **Confusing optimal value with a concrete witness.**
40. **Doing binary search on reals while updating ±1 like integers.**
41. **Ignoring float rounding/NaN breaking practical monotonicity.**
42. **Claiming sort+greedy solves all scheduling problems**, when many are much harder.
43. **Failing to guarantee a feasible upper bound, especially when sum=0.**
44. **Not testing D=1 or K=n.**
45. **Using y=x*2 in exponential search without guarding overflow.**
46. **Treating a brute-force oracle as a production algorithm.**
47. **Treating single-input performance as a worst-case proof.**
48. **Not verifying the solver honors the data contract.**

## 29. Binary Search with Real-Valued Answers

For real x, there is no "next candidate" x+1. A first-true pattern when lo is infeasible and hi is feasible:

~~~text
repeat a fixed number of iterations:
    mid = lo + (hi - lo) / 2

    if F(mid):
        hi = mid
    else:
        lo = mid

return hi
~~~

You can stop when hi−lo≤epsilon if precision and termination are carefully designed.

### Key Differences

- Do not use mid+1 or mid−1.
- Iteration count must be chosen from range and tolerance.
- Floating-point midpoint can round to lo or hi.
- Predicates with NaN or rounding jitter can break effective monotonicity.
- Do not promise bitwise exactness for reals as with exact integers.

If the problem requires an **exact integer answer**, prefer binary search over `long` with boundary certificates.

## 30. Self-Test Exercises with Answers

**Q1.** F(x)=false,false,true,true, minimize x uses which pattern?  
**Answer:** First true.

**Q2.** F(x)=true,true,false,false, maximize x uses which pattern?  
**Answer:** Last true.

**Q3.** In first true, when F(mid)=true, how do you update?  
**Answer:** hi=mid.

**Q4.** In first true, when F(mid)=false, how do you update?  
**Answer:** lo=mid+1.

**Q5.** In last true, when F(mid)=true, how do you update?  
**Answer:** lo=mid, using a right-biased midpoint.

**Q6.** In last true, when F(mid)=false, how do you update?  
**Answer:** hi=mid−1.

**Q7.** Which bound in first true must be guaranteed feasible?  
**Answer:** hi.

**Q8.** Which bound in last true must be guaranteed feasible?  
**Answer:** lo.

**Q9.** Shipping [1,2,...,10], D=5, answer?  
**Answer:** 15.

**Q10.** canShip(14) and canShip(15)?  
**Answer:** false and true.

**Q11.** Why lo=max(weights)?  
**Answer:** A single item cannot be split across days.

**Q12.** Why hi=sum(weights)?  
**Answer:** Everything can be shipped in one day when D≥1.

**Q13.** Two `Integer.MAX_VALUE` items, D=1, capacity?  
**Answer:** 4294967294.

**Q14.** Eating [3,6,7,11], H=8, minimum speed?  
**Answer:** 4.

**Q15.** What is ceil(11/4)?  
**Answer:** 3 hours.

**Q16.** Overflow-safe ceil division for positive a,b?  
**Answer:** (a−1)/b+1.

**Q17.** When H<n and all piles>0, does a solution exist?  
**Answer:** No.

**Q18.** Max gap [1,2,8,4,9], k=3?  
**Answer:** 3.

**Q19.** canPlace(3), canPlace(4)?  
**Answer:** true then false.

**Q20.** Why does max gap use last true?  
**Answer:** Requiring a larger gap makes feasibility harder.

**Q21.** Span between INT_MIN and INT_MAX?  
**Answer:** 4294967295.

**Q22.** Why not automatically delete duplicate stall coordinates?  
**Answer:** Each input record can be a distinct candidate.

**Q23.** Split [7,2,5,10,8] into k=2, answer?  
**Answer:** 18.

**Q24.** Does the split checker use ≤k or exact k?  
**Answer:** ≤k; with non-negative inputs and k≤n, groups can be further split into exact k groups.

**Q25.** Why does greedy split fail with negative numbers?  
**Answer:** A running sum exceeding T can drop back when negative elements are added.

**Q26.** Checker O(n), domain of U candidates, complexity?  
**Answer:** O(n log U), plus preprocessing.

**Q27.** Floor sqrt of `Long.MAX_VALUE`?  
**Answer:** 3037000499.

**Q28.** Why can r*r≤N fail on large `long` values?  
**Answer:** The multiplication overflows.

**Q29.** What boundary checks apply to a minimum answer x*?  
**Answer:** F(x*) is true and if x*>lo then F(x*−1) is false.

**Q30.** What boundary checks apply to a maximum answer x*?  
**Answer:** F(x*) is true and if x*<hi then F(x*+1) is false.

## 31. Pre-Submission Checklist

1. Is the goal minimize or maximize?
2. Is the exact meaning of x defined?
3. Does feasible(x) have a clear contract?
4. Is monotonicity proved in the right direction?
5. Is the checker both sound and complete?
6. If greedy is used, is there an exchange or induction proof?
7. Are contiguity, fixed order, and non-negativity preserved?
8. Is exact k distinguished from ≤k when required?
9. Is there a way to detect infeasible inputs?
10. Is lower bound no higher than the answer?
11. Is upper bound no lower than the answer?
12. For first true, is hi feasible?
13. For last true, is lo feasible?
14. Does midpoint avoid overflow on the actual range?
15. Does first true use hi=mid and lo=mid+1?
16. Does last true use lo=mid and hi=mid−1 with upper midpoint?
17. Is lo=hi handled?
18. Is `long` used for sums, distances, and capacities?
19. Is ceil division computed accurately and safely?
20. Is there early exit when the checker is guaranteed to fail?
21. Does the checker leave the input unmutated across calls?
22. If sorting is needed, is it done once before binary search?
23. Is O(T_check log U + T_pre) analyzed?
24. Tested empty/singleton/zero/duplicates?
25. Tested impossible inputs and invalid bounds?
26. Tested int extremes and long sqrt?
27. Used an independent brute-force oracle for small n?
28. Checked monotonicity over small ranges?
29. Checked boundary F(answer±1)?
30. Distinguished approximate real search from exact integer search?

## 32. Conclusion

**Binary search on the answer** turns optimization into an ordered sequence of feasibility questions. When **the answer domain is finite, search bounds are valid, the predicate is monotone, and the check is sound and complete**, each binary search step eliminates half the candidates and requires only O(log U) checker calls.

Two patterns to remember: **first true** for minimum thresholds where more resources make the task easier, and **last true** for maximum quality where higher thresholds make it harder. Shipping, eating speed, max-min distance, and split array share the same binary-search core while differing in **monotonicity direction, greedy proofs, and boundary handling**.

To write reliable Java solutions, start with **proving feasibility**, then pick lo/hi, `long` types, and midpoint calculation, and finally verify the answer with a brute-force oracle and two-sided boundary certificates.
