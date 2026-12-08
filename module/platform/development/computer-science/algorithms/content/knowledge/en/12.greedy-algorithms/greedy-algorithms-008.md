# The Fractional Knapsack Problem and Limits of Ratio-Based Selection

## 1. Problem: Which Item Should Be Taken First?

Given n item types. Each item i has **weight w[i]** and **value v[i]**. A knapsack has maximum capacity W. We want to select items to **maximize total value**, while keeping total weight at most W.

The most important distinction is whether items **can be divided**:

- **Fractional knapsack:** we can take any fraction x[i] from 0 to 1 of each item. Taking 40% of an item incurs 40% of its weight and yields 40% of its value.
- **0/1 knapsack:** we must take an item whole or not at all; x[i] can only be 0 or 1.

In fractional knapsack under standard assumptions, the **greedy strategy by value-to-weight ratio** is optimal. In 0/1 knapsack, that exact same strategy can give the wrong answer.

Because the two problems have nearly identical names, do not start coding as soon as you see the word "knapsack." Check whether items are divisible, how value scales when split, how many capacity constraints exist, and any co-selection/exclusion rules.

### Mathematical Model

Given weights w[i] > 0, values v[i] ≥ 0, and W ≥ 0. For fractional knapsack, let x[i] be the fraction of item i taken:

~~~text
maximize    sum(v[i] * x[i])

subject to  sum(w[i] * x[i]) <= W
            0 <= x[i] <= 1
~~~

This is a model with **one linear resource constraint**, besides bounds on x[i]. When splitting an item by fraction x[i], both cost and benefit must scale **linearly** with x[i]. If an item yields value only when taken whole, has a fixed activation fee, or interacts with other items, the model has changed.

**Objective and constraints must be clear:** "at most W" differs from "must use exactly W." With non-negative values, space may be left unused if items run out or only zero-value items remain; there is no requirement to stuff in useless items.

## 2. Value Density: Which Ratio Is Being Maximized?

For w[i] > 0, define **value density**:

~~~text
density[i] = v[i] / w[i]
~~~

It measures how many units of value one unit of weight of item i produces. This is the right criterion when a small amount of weight can be shifted from one item to another with proportional value gain/loss.

Example with three items:

| Item | Weight | Value | Value / weight |
| --- | ---: | ---: | ---: |
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

Knapsack capacity W=50. Descending density order is A, B, C. We take:

1. All of A: uses 10 weight, gains 60 value; 40 capacity left.
2. All of B: uses 20 more, gains 100 more; 20 capacity left.
3. Only 20/30 = 2/3 of C: uses remaining 20, gains (2/3)×120 = 80.

**Total value = 60 + 100 + 80 = 240**, total weight = 50.

Looking only at **absolute value** and picking C first because C has the highest value 120 can forfeit better value-per-unit-capacity portions. Looking only at **smallest weight** and picking A first happens to match density here, yet has no general reason to stay right.

Ratios must be computed in the **same unit of measurement**; if one weight is in grams and another in kilograms, normalize first. If values are costs to **minimize** rather than benefits to maximize, the same criterion cannot be reused without reformulating the problem.

## 3. Greedy Algorithm for Fractional Knapsack

With independent items, each usable at most once and arbitrarily divisible, the algorithm is:

1. Validate W≥0, all w[i]>0, and v[i]≥0.
2. Compute or compare ratios v[i]/w[i], sorting items **by descending density**.
3. Maintain `remaining = W`.
4. Inspect each item in order. If space remains, take weight `t = min(w[i], remaining)`, i.e., fraction `x[i] = t / w[i]`.
5. Add `v[i] × x[i]` to the answer, reduce `remaining` by t.
6. Stop when `remaining=0`; if items finish while the knapsack is not full, return total value achieved.

Pseudocode (non-negative weights/values domain already validated):

~~~text
fractionalKnapsack(items, capacity):
    sort items by (value / weight) descending
    remaining = capacity
    answer = 0

    for each item in items:
        if remaining == 0:
            break
        if item.value == 0:
            continue

        takenWeight = min(item.weight, remaining)
        fraction = takenWeight / item.weight
        answer += item.value * fraction
        remaining -= takenWeight

    return answer
~~~

Computing `fraction` is **floating-point/rational division**, not truncating integer division. In Java, if `takenWeight` and `weight` are integers, cast before dividing to get fractions below 1.

### Scan Invariant

After processing the first k items in descending density order:

- We have not exceeded initial capacity, and each processed item is taken in ratio [0,1].
- Chosen portions favor higher-density items over lower-density ones; if a lower-density item were taken while a higher-density item remained incomplete, an exchange could improve the result.
- `answer` equals the exact sum of `v[i]×x[i]` for taken parts; `remaining` equals W minus used weight.

If `remaining` hits 0, no space remains for further items; unexamined items have density no higher than the examined group. If items run out with `remaining>0`, all positive-value items have been taken and no choice remains to improve the objective.

**Optimality does not require every item to be fractional.** In the standard greedy solution, high-density items are taken whole, at most **one** item is taken fractionally at the capacity boundary, and remaining items are skipped. When multiple items tie on ratio, multiple optimal solutions may exist, including ones splitting several items; yet an optimal solution of the greedy structure described above always exists.

## 4. Why Is Ratio Selection Optimal? Exchange Proof

Do not conclude greedy works merely from a few examples. The **exchange argument** shows any feasible fractional solution can be transformed to favor high-density items without reducing total value.

Suppose ratios are sorted `d[1] ≥ d[2] ≥ ... ≥ d[n]`, with `d[i]=v[i]/w[i]`. Consider any feasible solution and two items `i<j`:

- Item i has density **at least as high** as item j.
- Item i is not yet fully taken: `x[i]<1`.
- Item j is taken in a positive amount: `x[j]>0`.

We can shift a weight amount δ from j to i, with:

~~~text
delta = min((1 - x[i]) * w[i], x[j] * w[j])

x[i] = x[i] + delta / w[i]
x[j] = x[j] - delta / w[j]
~~~

Total weight is **unchanged**, because we add δ to i and subtract δ from j. Fractions remain in [0,1]. Value gain is:

~~~text
delta * (d[i] - d[j]) >= 0
~~~

If `d[i]>d[j]` and `δ>0`, value increases strictly. If two densities tie, total value is unchanged, so ties can be broken arbitrarily.

Repeating this idea transforms an optimal solution into one where **all higher-density items are taken whole before any lower-density item is taken**, except at most one item at the capacity boundary. That is precisely the structure produced by the greedy algorithm.

### Which Assumptions Were Used?

The argument above depends on all of these conditions:

1. **Arbitrary fractions may be taken** of each item, not restricted to 0 or 1.
2. **Value and weight scale linearly** with the fraction taken: x times v and x times w.
3. **A single additive capacity constraint**, with no inter-item dependency rules.
4. **Every item has positive weight**, so density is well-defined and dividing δ/w is valid.
5. **Non-negative values**, so filling remaining capacity with beneficial parts never lowers the objective.

Dropping any key assumption can invalidate the exchange. For example, in 0/1 knapsack one cannot "withdraw 5 weight units" from an item that must be taken whole; with a "select at most one item" constraint, shifting some weight from one item to another could violate item count.

The **greedy-choice property** does not mean just any ratio works. You must identify the right ratio, prove the first-step choice can belong to an optimal solution, and prove later steps solve remaining capacity with the same structure.

## 5. Most Important Limitation: 0/1 Knapsack

Changing `x[i]` from the continuous interval `[0,1]` to the discrete set `{0,1}` yields the **0/1 knapsack problem**. Now every item must be taken whole or skipped whole.

Revisit A, B, C with W=50:

| Item | Weight | Value | Density |
| --- | ---: | ---: | ---: |
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

**Greedy by density while forced to take whole items:**

1. Take A, 40 left; total value 60.
2. Take B, 20 left; total value 160.
3. C weighs 30 and cannot fit; algorithm stops with **160**.

**Optimal 0/1 solution:** take B+C, using exactly 20+30=50, total value 100+120=**220**. This solution **skips A even though A has the highest density**. Thus, density greedy fails for 0/1: 160 < 220.

**Same data, three different outcomes:**

- **Fractional** knapsack: whole A + whole B + 2/3 C = **240**.
- **0/1 using density greedy**: A+B = **160**.
- **0/1 optimal**: B+C = **220**.

The fractional value 240 is not a valid 0/1 solution because C was split. However, it can serve as an **upper bound** for 0/1 under the same items and capacity: allowing fractions only enlarges the feasible set, so the relaxed optimal value is **at least** the 0/1 optimal value. This upper bound is useful in branch-and-bound search, though it does not directly yield an integer optimal solution.

### Why Did the Exchange Proof Break?

In the fractional problem, we could decrease C slightly and increase A slightly while keeping weight fixed and improving value. Under 0/1, partial taking or returning is forbidden; swapping can force dropping all of C, taking A, and leaving slack space. There is no guarantee the swapped item set is better.

This is a general lesson when evaluating greedy: **one small counterexample suffices to refute correctness for the whole problem class**, even if the algorithm gets the right answer on many datasets.

## 6. Plausible-Looking Choices That Do Not Guarantee 0/1 Optimality

Besides `v/w`, two other criteria come to mind. Both easily fail on 0/1 knapsack.

### Pick Highest Absolute Value First

Capacity W=10, three items:

- X: weight 9, value 10.
- Y: weight 5, value 9.
- Z: weight 5, value 9.

Picking X first by highest value gives 10, leaving 1 space. Yet picking Y+Z uses exact capacity 10 and yields **18**. High single-item value does not mean the best combination.

### Pick Lightest Item First

Capacity W=10:

- X: weight 1, value 1.
- Y: weight 10, value 100.

Always picking the lightest item takes X and leaves 9, unable to fit Y; total is just **1**, whereas picking Y yields **100**.

All these examples remind us that **value magnitude**, **lightness**, and **value density** are local properties. The 0/1 problem depends on discrete combinations and how weights pack into capacity. None of those three local selection rules solves all 0/1 instances.

### A Special Case Where Greedy Can Work

If all items have the **same positive weight** and only a capacity constraint applies, picking the highest-value items first is optimal: every item consumes the exact same capacity, so replacing a lower-value item with a higher-value item does not increase weight. When all weights are equal, sorting by value is also equivalent to sorting by density.

That does not make the density rule a general 0/1 solution; it only points out an **extra assumption** under which greedy becomes valid.

## 7. Other Limitations of Ratio-Based Selection

### 7.1 Multiple Resource Constraints

If every item consumes both **weight** and **volume**, we have two inequalities rather than just W. The `v/w` ratio only measures efficiency per unit weight and might pick an item overly expensive in volume.

Example allowing fractions with weight capacity W=10 and volume capacity V=5:

| Item | Weight | Volume | Value | v/w |
| --- | ---: | ---: | ---: | ---: |
| A | 2 | 5 | 20 | 10 |
| B | 10 | 1 | 50 | 5 |

Greedy looking only at `v/w` takes all of A, exhausting V and getting 20. Yet taking all of B satisfies both W and V, getting **50**. Selecting by a single ratio therefore fails to solve the **multidimensional knapsack** problem in general, even when splitting items is allowed.

### 7.2 Group, Prerequisite, or Cardinality Constraints

If required to "pick at most one item," e.g. A=(w=1,v=2) and B=(w=10,v=15) with W=10, density of A is 2 while B is 1.5. Picking A by density yields 2, whereas picking B yields 15. If required to pick whole groups together, item-by-item selection can produce invalid combinations.

If an item helps only when another item is chosen, or carries an activation fee / group-completion bonus, value is no longer a linear sum `v[i]×x[i]`. The standard exchange proof cannot be used.

### 7.3 Non-Linear Value by Fraction Taken

For instance, a bottle of medicine works only when a full dose is taken, or a product has value only if delivered as an intact unit. Taking 30% of the mass need not deliver 30% of the value. Then the problem is not linear fractional knapsack, even if the item is physically divisible.

### 7.4 Objectives Other Than Maximizing Value Under One Capacity

If you want to **reach a minimum value with smallest weight**, **use exact capacity W**, **balance multiple knapsacks**, or **maximize a utility function with fixed costs**, sorting by `v/w` may not apply directly. First rewrite the objective, variable domains, and constraints; then look for a dedicated greedy proof.

### 7.5 Negative Values, Zero Weight, and Infinity

In the standard model, w>0 and v≥0. If an item has v<0 and is optional, taking any part of it lowers the objective and can be skipped; thus the demo algorithm **rejects** negative values to keep the contract clean.

If w=0 and v>0, the item is "capacity-free" so taking all of it helps, yet ratio `v/w` is undefined. Handle separately if allowed by the problem. With w=0,v=0, taking it or not leaves the objective unchanged; with negative weights, resource semantics change completely and this algorithm cannot be applied as-is.

If W=0, no positive-weight item can be taken and the answer is 0. If W≥sum of all weights, all positive-value items can be taken, and optimal value equals the sum of their values. **Do not** force the knapsack full when no beneficial items remain.

## 8. Comparing Ratios Exactly and Avoiding Arithmetic Bugs

A common implementation bug is computing ratios via **integer division**:

~~~java
long ratio = value / weight; // Truncates fractional part.
~~~

For example, 5/3 and 4/3 both truncate down to 1, even though true densities differ. Using `double` can suffer rounding discrepancies, and at extreme values `double` division can lose precision when distinguishing two very close ratios.

For non-negative `v` and positive `w` of type `long`, we can compare two densities `vA/wA` and `vB/wB` via cross-multiplication:

~~~text
vA/wA > vB/wB
    if and only if
vA*wB > vB*wA            (since wA, wB > 0)
~~~

However, never multiply directly in `long` if the product could overflow. Use **`BigInteger`** for the two products in Java to order accurately:

~~~java
BigInteger left = BigInteger.valueOf(a.value())
        .multiply(BigInteger.valueOf(b.weight()));
BigInteger right = BigInteger.valueOf(b.value())
        .multiply(BigInteger.valueOf(a.weight()));
int comparison = left.compareTo(right);
~~~

If `comparison` is positive, A has greater density than B. Using `BigInteger` for comparison avoids overflow even when both `v` and `w` individually fit in `long`.

**Never write** a comparator like `(int)(b.value()/b.weight() - a.value()/a.weight())` because casting and truncation can make unequal ratios tie or break comparator consistency. With huge integers, avoid subtracting two `long` products in a comparator as well.

### Computing Fractional Value

Once exact order is established, the value gained from a fractional item is:

~~~text
gained = value * (takenWeight / originalWeight)
~~~

This is an exact rational number when all inputs are integers. Converting to `double` aids illustration but introduces floating-point rounding error. In financial applications needing exact precision, consider **`BigDecimal` with explicit rounding rules**, or keep numerator/denominator in `BigInteger` until output formatting. Do not confuse rounded per-item display values with the exact density comparison criterion when exact optimality is needed.

### Ratio Ties and Determinism

If two items share the exact same `v/w`, taking either first in remaining capacity yields the **same optimal value** in the standard model, though the list of taken items may differ. For reproducible tests, break ties by name or initial index. Tie-breaking does not prove correctness; correctness comes from equal-density items providing identical value per unit weight.

## 9. Java 17+: Fractional Algorithm and 0/1 Counterexample

The program below uses **Java 17** and a small dataset that distinguishes all three outcomes: fractional greedy 240, 0/1 density greedy only 160, and 0/1 optimal 220.

- Record `Item` stores `id`, positive `long` weight, and non-negative `long` value.
- Comparator compares ratios via `BigInteger` cross-multiplication to prevent overflow and breaks ties by `id`.
- `fractionalKnapsack` uses a copy of the input list without mutating caller data.
- `zeroOneGreedyByDensity` illustrates **the flawed approach on general 0/1**.
- `bruteForceZeroOneDemo` enumerates all subsets as a reference **only for n≤20**, not a viable algorithm for large n.

Save to file **FractionalKnapsackDemo.java**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class FractionalKnapsackDemo {

    record Item(String id, long weight, long value) {
        Item {
            Objects.requireNonNull(id, "id");
            if (id.isBlank() || weight <= 0 || value < 0) {
                throw new IllegalArgumentException(
                        "id required; weight > 0; value >= 0");
            }
        }
    }

    record Pick(String id, long takenWeight, long itemWeight,
                double gainedValue) {}

    record Result(List<Pick> picks, double totalValue, long usedWeight) {}

    // Descending ratio; avoid long cross-multiplication due to overflow risk.
    private static final Comparator<Item> HIGH_DENSITY_FIRST = (a, b) -> {
        BigInteger left = BigInteger.valueOf(b.value())
                .multiply(BigInteger.valueOf(a.weight()));
        BigInteger right = BigInteger.valueOf(a.value())
                .multiply(BigInteger.valueOf(b.weight()));
        int comparison = left.compareTo(right);
        return comparison != 0 ? comparison : a.id().compareTo(b.id());
    };

    static Result fractionalKnapsack(List<Item> items, long capacity) {
        Objects.requireNonNull(items, "items");
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity must be >= 0");
        }

        List<Item> sorted = new ArrayList<>(items);
        for (Item item : sorted) {
            Objects.requireNonNull(item, "item");
        }
        sorted.sort(HIGH_DENSITY_FIRST);

        long remaining = capacity;
        double total = 0.0;
        List<Pick> chosen = new ArrayList<>();

        for (Item item : sorted) {
            if (remaining == 0) {
                break;
            }
            if (item.value() == 0) {
                continue; // No need to consume space for zero value.
            }

            long taken = Math.min(remaining, item.weight());
            double gained = ((double) item.value()) * taken / item.weight();

            chosen.add(new Pick(
                    item.id(), taken, item.weight(), gained));
            total += gained;
            remaining -= taken;
        }
        return new Result(List.copyOf(chosen), total, capacity - remaining);
    }

    // Demonstration only: picking whole items by density is NOT optimal for 0/1.
    static long zeroOneGreedyByDensity(List<Item> items, long capacity) {
        List<Item> sorted = new ArrayList<>(items);
        sorted.sort(HIGH_DENSITY_FIRST);
        long left = capacity;
        long value = 0;

        for (Item item : sorted) {
            if (item.weight() <= left) {
                left -= item.weight();
                value = Math.addExact(value, item.value());
            }
        }
        return value;
    }

    // Enumerate subsets to verify small examples; O(n * 2^n).
    static long bruteForceZeroOneDemo(List<Item> items, long capacity) {
        if (items.size() > 20) {
            throw new IllegalArgumentException("demo supports n <= 20");
        }

        long best = 0;
        int combinations = 1 << items.size();
        for (int mask = 0; mask < combinations; mask++) {
            long used = 0;
            long value = 0;
            boolean fits = true;

            for (int i = 0; i < items.size(); i++) {
                if ((mask & (1 << i)) == 0) {
                    continue;
                }
                Item item = items.get(i);
                if (item.weight() > capacity - used) {
                    fits = false;
                    break;
                }
                used += item.weight();
                value = Math.addExact(value, item.value());
            }
            if (fits) {
                best = Math.max(best, value);
            }
        }
        return best;
    }

    public static void main(String[] args) {
        List<Item> items = List.of(
                new Item("A", 10, 60),
                new Item("B", 20, 100),
                new Item("C", 30, 120));

        Result fractional = fractionalKnapsack(items, 50);
        for (Pick p : fractional.picks()) {
            System.out.printf(Locale.ROOT,
                    "%s: %d/%d, gained=%.1f%n",
                    p.id(), p.takenWeight(), p.itemWeight(), p.gainedValue());
        }
        System.out.printf(Locale.ROOT,
                "fractional = %.1f, used = %d%n",
                fractional.totalValue(), fractional.usedWeight());

        System.out.printf(Locale.ROOT,
                "capacity zero = %.1f%n",
                fractionalKnapsack(items, 0).totalValue());

        System.out.println("0/1 greedy = " +
                zeroOneGreedyByDensity(items, 50));
        System.out.println("0/1 optimal = " +
                bruteForceZeroOneDemo(items, 50));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac FractionalKnapsackDemo.java
java FractionalKnapsackDemo
~~~

**Exact stdout** for the dataset in `main`:

~~~text
A: 10/10, gained=60.0
B: 20/20, gained=100.0
C: 20/30, gained=80.0
fractional = 240.0, used = 50
capacity zero = 0.0
0/1 greedy = 160
0/1 optimal = 220
~~~

### Interpreting Results and API Constraints

Fractional uses weights 10+20+20=50; taking exactly 2/3 of item C yields 80 from C. 0/1 using density greedy cannot fit whole C into the 20 remaining space, yielding 160. Small-subset enumeration confirms B+C uses exactly 50 and achieves value 220.

`fractionalKnapsack` rejects negative capacity and null items; record `Item` rejects blank id, non-positive weight, and negative value. The input list is not sorted in place. Record `Pick` stores the taken **weight** rather than just a boolean flag so it can represent fractional items; `totalValue` uses `double` for clean demo printing and does not promise exact monetary precision.

The two 0/1 methods are **demonstration helpers on valid data**. In code, `zeroOneGreedyByDensity` does not re-validate every precondition; it receives the controlled `Item` list from `main`. `bruteForceZeroOneDemo` is only for verification with n≤20, as subset count grows as 2^n.

### Code Complexity

| Method | Time | Auxiliary memory | Role |
| --- | --- | --- | --- |
| fractionalKnapsack | O(n log n) ratio comparisons on fixed-width long data + O(n) scan | O(n) for sorted list and Picks | Optimal for fractional problem |
| zeroOneGreedyByDensity | O(n log n) | O(n) | 0/1 heuristic, can be wrong |
| bruteForceZeroOneDemo | O(n×2^n) | O(1) excluding input list and locals | Verifying optimum on small examples |

Because the comparator uses `BigInteger`, a single comparison costs more than a plain `double` comparison; for `long` operands up to 64 bits, products have bounded bit width, so comparisons remain O(n log n) in the fixed-machine-word model. If weights/values are arbitrary-precision integers, large-integer arithmetic cost must be included.

If the `Pick` list is not needed and only total value is wanted, one can skip storing picks and use slightly less memory **after sorting**; however, the copied list for sorting is still O(n) in the example. Sorting in place on a mutable array may have different space characteristics.

## 10. Solving 0/1 Instead of Ratio Greedy

When whole items must be taken and **weights are non-negative integers**, a familiar choice is dynamic programming (DP) by capacity:

~~~text
dp[c] = maximum total value with total weight at most c

initialize dp[c] = 0 for all c in [0, W]

for each item (weight, value):
    for c from W down to weight:
        dp[c] = max(dp[c], dp[c - weight] + value)

answer = dp[W]
~~~

The loop over `c` runs **descending** so each item is used at most once. Iterating ascending could reuse values updated from the same item at smaller capacities in the same pass, inadvertently turning 0/1 into **unbounded knapsack** (unlimited copies allowed).

With n items and integer capacity W, this DP takes O(nW) time and O(W) space. This is **pseudo-polynomial complexity**: W can be enormous when encoded in many bits, so O(nW) is not polynomial time in the bit-length of the input.

If W is huge or weights are not small integers, consider DP by total value (when values are small), meet-in-the-middle for moderate n, branch-and-bound with fractional upper bounds, approximation schemes like FPTAS under proper assumptions, or another solver matching the scale and constraints.

**Distinguish clearly:** standard fractional knapsack has an O(n log n) optimal greedy algorithm, whereas general 0/1 knapsack is a much harder combinatorial problem. Having nearly identical objective functions does not let you transfer a greedy proof from one to the other.

### Upper Bound from Fractional Relaxation

When searching for a 0/1 solution, one can compute a **value upper bound** by allowing undecided items to be taken fractionally in the remaining capacity. If that upper bound does not beat the best integer solution found so far, that branch needs no further exploration. Yet **an upper bound is not a 0/1 solution**; any final solution must still choose whole items.

## 11. Repeated Capacity Queries: Ratio Preprocessing

Suppose **the same item list** is queried repeatedly with different capacities W. Rather than re-sorting items for every W:

1. Sort items once by descending density.
2. Build `prefixWeight[k]` = total weight of the first k items, `prefixValue[k]` = total value of them.
3. For query W, use binary search to find the most initial items that fit whole.
4. If capacity and items remain, take the fractional remainder from the item right after the whole group.

Formula when the first k items are taken whole:

~~~text
used = prefixWeight[k]
value = prefixValue[k]

if k < n:
    extra = min(weight[k], W - used)
    value += extra / weight[k] * value[k]
~~~

For fixed data with `w>0`, `prefixWeight` increases strictly. An upper-bound binary search on `prefixWeight` finds the count of whole items; if `W ≥ total weight`, take everything. Handle zero-value items separately if avoiding pointless filling is desired.

**Cost:** sorting O(n log n) and building prefixes O(n), then each query runs in O(log n) with O(n) extra space. Beware overflow when summing `long` weights/values into prefix arrays; if totals can exceed `long`, use a wider representation. When only **one** capacity is queried, building full prefix tables is not necessarily worthwhile.

If the item list changes between queries (values, weights, or additions/removals), the ratio order and prefix sums become **stale**. They must be updated or rebuilt rather than using outdated data and claiming optimal answers.

## 12. Property-Based Testing, Not Just Example Testing

A good test suite should verify feasibility, value, and **optimality** within the fractional domain.

### Feasibility and Postconditions

- For each item, `0≤x[i]≤1`; when weight `w[i]>0`, `0≤takenWeight[i]≤w[i]`.
- Total taken weight does not exceed W.
- Total value equals the sum of `v[i]×x[i]` under the chosen arithmetic convention.
- No non-input items are invented and no item is taken more than 100%.
- If W=0, the empty solution has value 0; if n=0, result is 0.
- When all values are non-negative, increasing W **cannot decrease** the optimal value.
- If W ≥ sum of all positive weights and all items have non-negative value, optimal value equals the sum of all positive values.

### Optimality Checks

- Relative to any item taken partially, every item with **strictly higher** density must be taken whole (except zero-value items that need not be taken).
- When W is less than total weight of positive-value items, the standard algorithm fills capacity completely; no space is left empty while positive-density item mass remains available.
- If multiple items tie in density, reordering among them leaves total optimal value unchanged, though the `Pick` list may change.
- For small n, compare against a fractional solution built by checking all boundary orderings or an exact linear programming solver; do not use the 0/1 optimum as "ground truth" for the fractional problem.
- To refute greedy 0/1, use the A,B,C counterexample above; heuristic result 160 differs from optimum 220.

### Edge-Case Suite

| Case | Expected behavior |
| --- | --- |
| No items, W≥0 | Value 0, empty Picks |
| W=0 | Value 0, zero capacity used |
| W smaller than all weights | Can take a fraction of the highest-density item |
| W equals total weight | Takes all positive-value items |
| Two equal densities | Multiple optimal solutions; total value unchanged |
| Value 0 | No need to consume capacity for that item |
| Weight 0 | Rejected by demo API; if extended, handle separately |
| Negative value | Rejected by demo API |
| Negative W, null item, blank id | Rejected per contract |
| Huge `long` value and weight | `BigInteger` cross-multiplication comparator avoids overflow; `double` totalValue may round |
| 0/1 using A,B,C, W=50 | Density greedy 160, integer optimum 220 |
| Fractional using A,B,C, W=50 | Optimum 240 |

### Self-Practice Exercises

1. Given items `(w,v)` as `(4,20)`, `(6,18)`, `(10,50)` and `W=12`. Compute densities, sort, determine the fraction taken of each item, and find the fractional optimal value. Explain why picking by absolute value can differ from picking by density.
2. With `A=(10,60)`, `B=(20,100)`, `C=(30,120)`, `W=50`, list all feasible 0/1 combinations and prove optimum 220; compare against fractional answer 240.
3. Construct counterexamples for three 0/1 strategies: lightest item first, highest value first, highest ratio first. State capacity conditions and the better solution.
4. Given two items with equal `v/w`. Prove that shifting weight `δ` from one to the other keeps total value unchanged while maintaining feasibility.
5. Modify the specification so each item also has a volume and the knapsack is bounded by both `W` and `V`. Use the A, B example in this lesson to explain why weight-only density is insufficient.
6. Write 0/1 DP over integer capacity `W` and explain why the `c` loop must go **downward**. Test with a single item to catch the reuse-same-item bug.
7. With 100,000 items and many `W` queries, design a solution using `prefixWeight`/`prefixValue` and binary search over the density-sorted list. Analyze build cost, query cost, and invalidation when items change.
8. If values and weights are `long` values near `Long.MAX_VALUE`, compare two ratios via overflow-safe cross-multiplication; explain why casting to `double` or multiplying `long` directly can cause errors.

**Conclusion:** fractional knapsack is a textbook greedy lesson because it has a **greedy-choice property proved by exchange**: taking the highest value per unit weight first never degrades solution quality when all items are linearly divisible under one resource constraint. When switching to **0/1** knapsack, adding constraints, or changing the value function, the exchange argument may fail. Always verify the **model and proof** before trusting a plausible-looking ratio.
