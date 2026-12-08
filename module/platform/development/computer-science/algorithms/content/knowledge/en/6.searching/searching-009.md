# Binary Search on the Answer

**Binary search on the answer** is a technique that turns an **optimization** problem into repeated checks of a **true/false** question: "Given candidate value `x`, does a valid solution meeting the requirements exist?". If the true/false answer flips in **one direction** as `x` increases, we can use binary search to locate the **optimal boundary** instead of testing every value one by one.

This is an important variant of binary search in algorithms. We are not necessarily searching for an element inside a sorted array; we are searching for the value of a parameter such as **minimum capacity**, **minimum speed**, **least time**, or **maximum length** satisfying a condition. The essential prerequisite is **monotonicity of the check function**, not that the input data be sorted.

## 1. From an optimization problem to a feasibility check

Suppose a problem asks: "What is the minimum capacity of a ship to transport all packages within at most `D` days?". Let `C` be a trial capacity and define:

```text
canShip(C) = true  if all cargo can be shipped in at most D days
           = false if it cannot
```

If shipping is possible with capacity `C`, then with any larger capacity `C'` the exact same schedule still works. Hence the values of `canShip(C)` as `C` increases look like:

```text
C:          ...  4   5   6   7   8   9   ...
canShip(C): ...  F   F   T   T   T   T   ...
                       ^ first true boundary: C = 6
```

This is a **minimum feasible value** (first true) problem. Instead of testing every capacity sequentially, we test at the midpoint of the range and discard half of the candidates.

Similarly, the problem "cut ribbons into **at least K pieces**, what is the maximum length of each piece?" yields a check function shaped **true then false** as the trial length increases. We need the **largest still-true value** (last true).

The two forms must be distinguished right from the specification:

| Form | State as `x` increases | Goal | Action when check is true |
| --- | --- | --- | --- |
| **Minimize feasible** | `F F F T T T` | Find smallest `x` with `P(x)=true` | Shrink upper bound to `mid`. |
| **Maximize feasible** | `T T T F F F` | Find largest `x` with `P(x)=true` | Raise lower bound to `mid`. |

**Monotonicity** means that once the state transitions, it never flips back within the domain considered. If results are `F T F T`, boundary binary search has no valid basis.

## 2. Four steps to design the algorithm

1. **Choose the optimization variable `x`:** specify its unit, domain (integer or real), and whether the goal is min or max. For instance, `x` is the integer capacity of the ship.
2. **Write `feasible(x)`:** it only needs to return `true/false`, but must be accurate for every `x` in the domain. Many problems use **greedy**, schedule simulation, or a graph algorithm inside the check.
3. **Prove monotonicity:** explain why if `x` is feasible, larger (or smaller) values remain feasible. Do not rely merely on a few examples looking monotonic.
4. **Determine bounds and invariants:** find a range containing the optimum, handle infeasible cases, and pick bound updates matching first true or last true.

For integer values, each check halves the range roughly by two. If there are initially `R` candidate values and one `feasible` call costs `T(n)`, the total cost is typically **O(T(n) · log R)** plus initialization/auxiliary steps. Never claim the entire algorithm is just O(log R) if each check scans `n` elements.

## 3. Template for minimum feasible value (first true)

Suppose `P(x)` has shape `false...false,true...true` on integer interval `[low, high]`, and `P(high)=true` is known for certain. Pseudocode template:

```text
ALGORITHM MIN_FEASIBLE(low, high)
    REQUIRE low <= high
    REQUIRE P(high) = true
    // P is monotonic: if P(x) is true then P(y) is true for all y >= x.

    WHILE low < high DO
        mid <- low + FLOOR((high - low) / 2)

        IF P(mid) THEN
            high <- mid
        ELSE
            low <- mid + 1
        END IF
    END WHILE

    RETURN low
END ALGORITHM
```

**Why is it correct?**

- Before and after every iteration, **there remains a true candidate inside `[low,high]`** (because the right bound starts true and is only updated to another true point).
- If `P(mid)` is true, no value larger than `mid` can be a **smaller** answer, so keep `mid` and the left part: `high = mid`.
- If `P(mid)` is false, every value less than or equal to `mid` is also false by monotonicity, so discard them: `low = mid + 1`.
- When `low == high`, only one candidate remains, and it is the smallest feasible value.

The midpoint uses **floor division**. Whenever `low < high`, `mid < high`, so updating either `high = mid` or `low = mid + 1` always shrinks the interval; infinite loops cannot occur.

The formula `low + (high - low)/2` in Java avoids overflow risk from directly adding `low + high`, provided `high - low` is representable in the chosen numeric type. If the range can span both numeric extremes, handle overflow explicitly.

**No solution found:** the template above is valid only when a feasible right bound exists. If `P(high)` is still false, never return `high` as an answer; widen bounds, change the domain, or return a "no solution" status per specification.

## 4. Core example: minimum ship capacity to deliver on time

**Problem:** Given a sequence of positive integer package weights `weights[0..n-1]`; a ship loads them day by day in the **given order**, without splitting a package or reordering. Each day carries a contiguous group whose total weight does not exceed `capacity`. Find the smallest integer capacity to ship all cargo in **at most `days` days**.

Preconditions: non-null array with at least one package; every weight is **positive**; `days ≥ 1`. When allowed at most `days` days and `days` exceeds the number of packages, the minimum capacity is still the heaviest package weight.

### Choosing the search range

- **Lower bound `low = max(weights)`:** the ship must hold at least the heaviest package since packages cannot be split.
- **Upper bound `high = sum(weights)`:** a ship holding the total weight can deliver everything in one day, so it is definitely feasible for `days ≥ 1`.
- With `int` package weights, accumulate the sum using `long` to avoid overflow when there are many packages.

Thus the optimum always exists in `[max(weights),sum(weights)]` under the stated conditions.

### Checking a capacity greedily

For a trial capacity `C`, iterate through packages in order; pack **as many consecutive packages as possible** each day without exceeding `C`, moving to a new day when the next package does not fit.

```text
ALGORITHM CAN_SHIP(weights, days, C)
    IF any weight > C THEN
        RETURN false
    END IF

    usedDays <- 1
    currentLoad <- 0

    FOR EACH weight IN weights DO
        IF currentLoad + weight > C THEN
            usedDays <- usedDays + 1
            currentLoad <- weight
        ELSE
            currentLoad <- currentLoad + weight
        END IF
    END FOR

    RETURN usedDays <= days
END ALGORITHM
```

**Why is greedy correct?** For a fixed capacity `C` and package order, packing as many initial packages as possible into day 1 cannot force more days overall than a schedule that leaves unnecessary empty space. Applying the same reasoning to the remaining cargo shows the greedy packing uses the **minimum possible number of days** for capacity `C`. Hence, if greedy requires more than `days` days, no valid in-order split can use fewer days.

The check visits each package once: **O(n)** time and **O(1)** auxiliary space. When capacity increases, the old schedule remains valid, so `CAN_SHIP(C)` is **monotonic false → true**.

### Tracing the search

Take `weights = [3,2,2,4,1,4]`, `days = 3`. Initial bounds `low=4`, `high=16`.

| Iteration | `low` | `high` | `mid` | `CAN_SHIP(mid)` | Update |
| --- | ---: | ---: | ---: | --- | --- |
| 1 | 4 | 16 | 10 | True: splits in ≤3 days. | `high=10` |
| 2 | 4 | 10 | 7 | True: `[3,2,2]`, `[4,1]`, `[4]`. | `high=7` |
| 3 | 4 | 7 | 5 | False: needs 4 days. | `low=6` |
| 4 | 6 | 7 | 6 | True: `[3,2]`, `[2,4]`, `[1,4]`. | `high=6` |

Both bounds meet at `6`, so the minimum capacity is **6**. Capacity `5` forces splitting into `[3,2]`, `[2]`, `[4,1]`, `[4]`: four days. Checking only that `6` is feasible is not enough; we must prove `5` is infeasible and rely on monotonicity to eliminate all smaller values.

## 5. Another example: minimum processing speed

Given `n` piles of bananas, each containing a positive integer `piles[i]`. Each hour, only one pile can be processed at up to `k` items/hour; if the pile has fewer than `k` items left, it finishes within that hour without switching to another pile in the same hour. Find the **smallest** positive integer speed to finish within at most `h` hours.

If all piles are nonempty and `h < n`, the problem has **no solution** under this model: every pile needs at least its own hour. When `h ≥ n`, the answer lies in `[1,max(piles)]`.

At speed `k`, the hours required for pile `p` is **`ceil(p/k)`**. The exact check is:

```text
CAN_FINISH(k) =
    (SUM over every pile p of CEIL(p / k)) <= h
```

As `k` increases, the required hours cannot increase, so the check function also has shape **false → true**. This is still the first-true template, differing only in how `feasible` is built.

Example `piles=[3,6,7,11]`, `h=8`:

- Speed `k=3`: hours are `1+2+3+4=10`, infeasible.
- Speed `k=4`: hours are `1+2+2+3=8`, feasible.
- Since `k=3` fails and `k=4` succeeds, the minimum speed is **4**.

In Java, for `p ≥ 0` and `k > 0`, `ceil(p/k)` can be computed as `(p + (long)k - 1)/k`. Casting to `long` before adding avoids `int` overflow when `p` is large. Total hours should also use `long` to prevent overflow across many piles.

## 6. Dual case: finding the maximum feasible value (last true)

Not every optimization asks for "smallest true". For instance, given ribbons of positive integer lengths `lengths[]`; cut them into segments of equal integer length `L`, so each ribbon yields `floor(lengths[i]/L)` pieces. The goal is the **maximum length `L ≥ 1`** yielding **at least `K`** pieces in total.

As `L` grows, the number of pieces can only stay the same or decrease. Hence `CAN_CUT(L)` has shape **true → false**. We seek **last true**.

If the total length of all ribbons is **less than `K`**, even length `L=1` cannot produce `K` pieces, so there is no solution (the Java example uses convention `0`). If `CAN_CUT(1)=true`, search within `[1,max(lengths)]`.

```text
ALGORITHM MAX_FEASIBLE(low, high)
    REQUIRE low <= high
    REQUIRE P(low) = true
    // P is monotonic: true...true,false...false.

    WHILE low < high DO
        mid <- low + CEIL((high - low) / 2)

        IF P(mid) THEN
            low <- mid
        ELSE
            high <- mid - 1
        END IF
    END WHILE

    RETURN low
END ALGORITHM
```

Here the midpoint must **round up**, because when `low` and `high` differ by 1, rounding down gives `mid=low`; the branch `P(mid)=true` sets `low=mid` and loops forever. With ceiling midpoint, every iteration strictly shrinks the interval.

**Example:** `lengths=[9,7,5]`, `K=5`. For `L=3`, we get `3+2+1=6` pieces, feasible. For `L=4`, only `2+1+1=4` pieces, infeasible. The correct maximum is **`L=3`**. Every ribbon's full length need not be used; leftover remainders can be discarded.

Accumulate piece counts in `long`, and stop early once `K` is reached. One check takes O(n); the search range has length `M=max(lengths)`, giving total cost **O(n log M)**.

## 7. Complete Java 17+ program

The file below covers both **first true** (ship capacity, eating speed) and **last true** (ribbon length). Methods validate inputs per specification; search results use `long` when sums may exceed `int`.

Create **`AnswerBinarySearchDemo.java`**:

```java
public class AnswerBinarySearchDemo {

    public static long minShipCapacity(int[] weights, int maxDays) {
        if (weights == null || weights.length == 0 || maxDays < 1) {
            throw new IllegalArgumentException("Invalid shipping input");
        }

        long low = 0;
        long high = 0;
        for (int weight : weights) {
            if (weight <= 0) {
                throw new IllegalArgumentException("Weights must be positive");
            }
            low = Math.max(low, weight);
            high += weight;
        }

        while (low < high) {
            long mid = low + (high - low) / 2;
            if (canShip(weights, maxDays, mid)) {
                high = mid;
            } else {
                low = mid + 1;
            }
        }
        return low;
    }

    private static boolean canShip(int[] weights, int maxDays, long capacity) {
        int usedDays = 1;
        long load = 0;

        for (int weight : weights) {
            if (weight > capacity) {
                return false;
            }
            if (load + weight > capacity) {
                usedDays++;
                load = weight;
                if (usedDays > maxDays) {
                    return false;
                }
            } else {
                load += weight;
            }
        }
        return true;
    }

    public static int minEatingSpeed(int[] piles, int hours) {
        if (piles == null || piles.length == 0 || hours < piles.length) {
            throw new IllegalArgumentException("Invalid eating input");
        }

        int low = 1;
        int high = 0;
        for (int pile : piles) {
            if (pile <= 0) {
                throw new IllegalArgumentException("Piles must be positive");
            }
            high = Math.max(high, pile);
        }

        while (low < high) {
            int mid = low + (high - low) / 2;
            if (canFinish(piles, hours, mid)) {
                high = mid;
            } else {
                low = mid + 1;
            }
        }
        return low;
    }

    private static boolean canFinish(int[] piles, int hours, int speed) {
        long usedHours = 0;
        for (int pile : piles) {
            usedHours += (pile + (long) speed - 1) / speed;
            if (usedHours > hours) {
                return false;
            }
        }
        return true;
    }

    public static long maxRibbonLength(int[] lengths, long pieces) {
        if (lengths == null || lengths.length == 0 || pieces < 1) {
            throw new IllegalArgumentException("Invalid ribbon input");
        }

        long total = 0;
        long high = 0;
        for (int length : lengths) {
            if (length <= 0) {
                throw new IllegalArgumentException("Lengths must be positive");
            }
            total += length;
            high = Math.max(high, length);
        }

        if (total < pieces) {
            return 0; // Cannot cut enough pieces of length at least 1.
        }

        long low = 1; // Guaranteed feasible.
        while (low < high) {
            long mid = low + (high - low + 1) / 2;
            if (canCut(lengths, pieces, mid)) {
                low = mid;
            } else {
                high = mid - 1;
            }
        }
        return low;
    }

    private static boolean canCut(int[] lengths, long pieces, long size) {
        long count = 0;
        for (int length : lengths) {
            count += length / size;
            if (count >= pieces) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) {
        int[] weights = {3, 2, 2, 4, 1, 4};
        System.out.println("ship3=" + minShipCapacity(weights, 3));
        System.out.println("ship1=" + minShipCapacity(weights, 1));
        System.out.println("ship6=" + minShipCapacity(weights, 6));
        System.out.println("ship10=" + minShipCapacity(
                new int[]{1,2,3,4,5,6,7,8,9,10}, 5));

        System.out.println("eat8=" + minEatingSpeed(
                new int[]{3,6,7,11}, 8));
        System.out.println("eat5=" + minEatingSpeed(
                new int[]{30,11,23,4,20}, 5));
        System.out.println("eat6=" + minEatingSpeed(
                new int[]{30,11,23,4,20}, 6));

        int[] ribbons = {9, 7, 5};
        System.out.println("ribbon5=" + maxRibbonLength(ribbons, 5));
        System.out.println("ribbon22=" + maxRibbonLength(ribbons, 22));
    }
}
```

Compile and run:

```bash
javac AnswerBinarySearchDemo.java
java AnswerBinarySearchDemo
```

**Exact output:**

```text
ship3=6
ship1=16
ship6=4
ship10=15
eat8=4
eat5=30
eat6=23
ribbon5=3
ribbon22=0
```

All optimization methods leave the input array untouched; check methods only read data. `maxRibbonLength` returns `0` when enough positive-length pieces cannot be cut, which is a **specific output convention** of this example; invalid arguments like `pieces < 1` throw exceptions instead.

Early exit in `canShip` and `canFinish` when exceeding the limit does not alter correctness: for a fixed trial capacity or speed, days/hours already consumed cannot shrink by processing more packages or piles.

## 8. Invariants, correctness proof, and termination

A sound binary search on the answer requires two layers of proof:

**Layer 1 — correctness of `feasible(x)`:** the function returns exact true/false for candidate `x`. For instance, `canShip` uses greedy packing that achieves the minimum number of days for that capacity; `canFinish` sums `ceil(p/k)` hours accurately; `canCut` counts total cut pieces accurately.

**Layer 2 — monotonicity and search-range invariant:**

- For **first true**, `[low,high]` always contains **first true**, and `high` stays a valid true candidate; when `P(mid)` is true we keep `mid` via `high=mid`, and when false we discard `mid` via `low=mid+1`.
- For **last true**, `[low,high]` always contains **last true**, and `low` stays a valid true candidate; when `P(mid)` is true we keep `mid` via `low=mid`, and when false we discard `mid` via `high=mid-1`.

Both use `while (low < high)`, and every iteration reduces the **number of candidate values**. First true rounds midpoint down; last true rounds midpoint up to guarantee progress.

When `low == high`, the invariant and monotonicity prove this is the optimal boundary. That proves **optimality**, which is stronger than merely checking that the returned answer is feasible.

## 9. Distinguishing binary search on answer vs. on sorted arrays

| Criterion | Binary search in a sorted array | Binary search on the answer |
| --- | --- | --- |
| Search domain | Indices/elements of a sorted sequence. | Potential answer values, usually integers. |
| Comparison condition | Compare target key with middle element. | Invoke a feasibility check `P(mid)`. |
| Monotonicity | Guaranteed by the array's sort order. | Must be **proven** that feasibility switches in one direction as candidate grows. |
| Output | Index, insertion position, or not-found status. | Minimum/maximum optimal value satisfying constraints. |
| Cost | Typically O(log n) with O(1) random access. | O(T(n) log R) if one check costs T(n). |

Some problems admit both perspectives under different data layouts, but never apply binary search just because a problem involves numbers or the word "minimum". **Monotonicity of the check condition is the decisive criterion.**

## 10. Common mistakes

1. **Failing to prove monotonicity.** For example, if feasibility alternates true, false, true as `x` grows, halving the interval is invalid.
2. **Confusing optimization direction.** First true (`F→T`) must retain `mid` on the right when true; last true (`T→F`) must retain `mid` on the left when true.
3. **Choosing unguaranteed bounds.** For ship capacity, upper bound `sum(weights)` always holds; for ribbons, you must check whether length 1 even yields `K` pieces.
4. **Bound updates causing an infinite loop.** In last true, rounding midpoint down with `low=mid` leaves the interval unchanged when only two values remain.
5. **Dropping boundary candidates.** Setting `high=mid-1` when `P(mid)` is true in first true can eliminate the exact answer.
6. **Buggy check function.** For instance, in ship capacity you cannot reorder packages or split one package across two days; in eating speed you cannot switch piles within the same hour.
7. **Not handling infeasible cases.** When no value in the range is feasible, return the appropriate status or reject input rather than returning an arbitrary endpoint.
8. **Integer overflow.** `sum(weights)`, hour totals, and `ceil(p/k)` need wide enough types; do not write `(low+high)/2` if the sum can overflow.
9. **Forgetting the check's cost.** Never report O(log R) when every check scans an O(n) array.
10. **Confusing "at most" vs. "exactly".** The ship problem here allows **at most** `days` days. Changing it to an exact number of days with no-empty-day constraints requires adjusting the specification.

## 11. Checklist for applying to a new problem

- **Candidate:** What does `x` represent, what type and unit, and are we minimizing or maximizing?
- **Check:** Can `feasible(x)` be written accurately for all `x`? What is its cost `T(n)`?
- **Monotonicity:** Can you explain `F→T` or `T→F` across the entire domain?
- **Bounds:** Do `low`/`high` enclose the optimum? Is one bound already known feasible? Could there be no solution?
- **Updates:** First true rounds down and sets `high=mid` on true; last true rounds up and sets `low=mid` on true.
- **Edges and arithmetic:** Test single-element ranges, all-feasible cases, optima at endpoints, huge inputs, and overflow-prone expressions.
- **Proof:** Combine correctness of `feasible`, monotonicity, interval invariant, and shrinking range size.

## 12. Practice exercises with solutions

**Question 1.** For `weights=[3,2,2,4,1,4]`, `days=3`, why can capacity `5` not be chosen? **Answer:** maximum in-order packing requires four groups `[3,2]`, `[2]`, `[4,1]`, `[4]`. Since greedy minimizes days, no valid schedule uses at most three days with this capacity.

**Question 2.** If a problem has `P(x)` shaped `T T T F F`, what do we find via binary search? **Answer:** we find the **last true** position, i.e., the largest feasible value. Rounding midpoint up ensures the loop shrinks when updating `low=mid`.

**Question 3.** Why is ship capacity's runtime `O(n log R)`, where `R=sum(weights)-max(weights)+1`? **Answer:** each check takes O(n) operations and binary search performs O(log R) checks. Also count O(n) upfront to find the sum and maximum.

**Question 4.** Is speed `k=3` enough for `piles=[3,6,7,11]`, `h=8`? **Answer:** no; hours needed are `1+2+3+4=10`. With `k=4`, hours are `1+2+2+3=8`, so the minimum answer is 4.

**Question 5.** Why can ribbons `[9,7,5]` not produce at least five pieces of length 4? **Answer:** maximum pieces are `floor(9/4)+floor(7/4)+floor(5/4)=2+1+1=4`. Length 3 yields six pieces, so the optimum is 3.

**Question 6.** Suppose `low=8`, `high=9` in last true with `P(8)=true`, `P(9)=false`. What happens if `mid=floor((low+high)/2)`? **Answer:** `mid=8` and `low=8` stays unchanged; the loop runs forever. Rounding up gives `mid=9`, then `high=8`, terminating.

**Question 7.** If `P(x)` is always false on `[1,100]`, can you call the first-true template in Section 3 directly? **Answer:** no, because precondition `P(high)=true` is not satisfied. Report no solution in range or widen the range per specification.

**Question 8.** Why does the ship problem's input array not need to be sorted before searching? **Answer:** the algorithm searches over **capacities**, not array indices. The check function iterates packages in their given input order, and monotonicity comes from larger capacity never turning a feasible schedule infeasible.

**Key takeaway:** binary search on the answer is the technique of **locating the boundary of a monotonic feasibility condition**. To make results both fast and correct, build an exact check function, prove monotonicity, ensure bounds enclose the optimum, and update bounds consistently with minimizing or maximizing.