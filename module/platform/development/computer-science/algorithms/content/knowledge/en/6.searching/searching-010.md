# Finding the Search Range by Doubling (Exponential Search)

When you want to find a value or threshold using **binary search**, you normally need to know **the index interval or value interval that may contain the answer** upfront. If the upper bound is not yet known, an efficient way to determine an interval is **doubling the trial bound**: check milestones `1, 2, 4, 8, 16, ...` until passing or reaching the answer, and only then run binary search within the bracketed interval.

This technique is commonly called **exponential search**, **doubling search**, or **bound search by doubling**. It is a technique for *locating a search domain*, not checking elements sequentially. Its two phases play distinct roles:

1. **Expansion (galloping/doubling):** multiply the bound exponentially to quickly enclose the target position or threshold.
2. **Contraction (binary search):** use ordering or monotonicity to pinpoint the exact answer inside the enclosed domain.

For example, finding `46` in a sorted sequence:

```text
Index:   0   1   2   3   4   5   6   7   8    9    10
Value:   2   5   9  14  21  31  46  64  85  110   143

Probe by doubling index:
            1: a[1] = 5  < 46
            2: a[2] = 9  < 46
            4: a[4] = 21 < 46
            8: a[8] = 85 >= 46

Candidate range after expansion: [5, 8]
Binary search in [5, 8] → finds 46 at index 6.
```

We do not probe indices `0,1,2,3,...` one by one. Each expansion step doubles the reach, so after `k` expansions we have checked up to roughly `2^k`.

## 1. Why find a range before pinpointing the answer?

Standard binary search starts with a known interval, such as `[0, n-1]` on an array of length `n`. Each step halves the interval because the data is ordered. However, there are situations where we **do not know a tight upper bound near the answer**:

- The array is sorted, the answer is expected near the front, and we want a small bracket before binary searching.
- A random-access index store whose effective length is not immediately known; we must check access limits before using doubling indices.
- Finding the **smallest threshold** satisfying a monotonic condition, such as the minimum resource units to meet a requirement, without a tight precomputed upper bound.
- A check function `P(x)` transitions from **false to true** as `x` increases; we can double `x` until encountering the first true milestone.

**The decisive prerequisite is orderedness/monotonicity.** Without a basis guaranteeing that a check result eliminates everything smaller or larger, doubling followed by binary search can return wrong answers.

In particular, **sorted arrays** and **monotonic predicate functions** are related variants with different contracts: in an array we look for **a specific value**, whereas in a threshold problem we typically look for **the first position making the condition true**.

## 2. Exponential Search on a sorted array

**Problem.** Given an array `a` sorted **nondecreasingly** (equal values are allowed) and a value `target`. Return **any index** with `a[i] == target`; if absent, return `-1`. Indexing starts at `0`.

Let `n=a.length`. We proceed as follows:

1. If `n=0`, return `-1`.
2. If `a[0]==target`, return `0` immediately. If `a[0]>target`, return `-1` because the sequence is sorted and all remaining elements are at least `a[0]`.
3. Start with `probe=1` and `left=1`. While `probe<n` and `a[probe]<target`, we know for certain that **every element up through `probe` is less than the target**. Thus update `left=probe+1` and double `probe`.
4. Upon stopping, set `right=min(probe,n-1)`. If `left>right`, no candidates remain. Otherwise, binary search within the **closed index interval** `[left,right]` and return the found index or `-1`.

### Why must the array be sorted?

If at `probe=4` we see `a[4]<target`, only nondecreasing order lets us deduce that all values at indices `0..4` are also smaller than `target`. That deduction justifies discarding the entire prefix without checking each element.

In an unsorted array, a value at index `4` smaller than `target` **tells you nothing** about values at earlier indices. Discarding the prefix there is invalid. If the input is unsorted, either sort beforehand (counting that cost) or pick another suitable method.

### Invariant of the expansion phase

After each check `a[probe]<target` and update `left=probe+1`, we maintain:

> Every index **smaller than `left`** cannot hold `target`.

Initially, after checking `a[0]` and seeing it is smaller than target, `left=1`, so the invariant holds. When `a[probe]<target`, nondecreasing order guarantees every index up through `probe` is smaller than target; hence advancing `left` skips no solution.

When expansion stops, there are two possibilities:

- **`probe<n` and `a[probe]>=target`:** if the sought value exists, it lies in `[left,probe]`. Everything left of `left` is already eliminated; everything right of `probe` cannot hold a value smaller than `a[probe]`. If `a[probe]==target`, this milestone itself is already a valid solution.
- **`probe>=n`:** we have passed the array length; nothing exists beyond `n-1`. Any remaining solution, if present, must lie in `[left,n-1]`.

Afterward, standard binary search preserves the invariant that **if a solution exists, one lies inside the active interval**, shrinking the interval until found or empty.

### Duplicate values

With `[1,3,3,3,5,8]` and `target=3`, the algorithm may return index `1`, `2`, or `3` depending on how binary search steps land. The contract here requires only **any valid position**. If a problem requires the **first position**, switch the binary search phase to a **lower bound** variant within the bracket containing the first position; never assume an arbitrary-position search meets that stricter contract.

## 3. Why check index bounds and numeric overflow?

Milestones `1,2,4,8,...` grow very fast. For a finite-size array, never access `a[probe]` when `probe>=n`. In Java, the condition:

```java
while (probe < a.length && a[(int) probe] < target) {
    // ...
}
```

works safely because `&&` evaluates left to right with **short-circuiting**: if `probe<a.length` is false, the array access expression is never executed.

We use `long probe` so doubling cannot overflow `int` before comparing against the array length. Whenever `probe<a.length` holds, `probe` fits within `int` index range, so casting `(int)probe` is safe. Once past the length, only use `Math.min(probe, (long)n-1)` to clamp to the last index; never cast an out-of-range `probe` into an array index.

**Never let an index grow unboundedly.** In a numeric-domain problem where the condition might *never become true*, an unbounded doubling loop would never terminate; you need a real maximum bound or a mathematical proof that a true threshold exists. With finite numeric types, also guard doubling against overflow.

## 4. Java 17+ example: value search and threshold search

The program below illustrates two independent applications of doubling:

- `exponentialSearch` finds **an index** equal to `target` in a nondecreasing sorted array.
- `firstTrueUpTo` finds **the smallest nonnegative integer `x`** satisfying `condition.test(x)` on `[0,maxX]`, where `condition` has shape **false...false, true...true**.

`firstTrueUpTo` returns `-1` when the condition is false for every number in the domain; `maxX` is an actual upper limit, not an assumption of an infinite space. Neither function allocates extra arrays.

Save the program as **`DoublingSearchDemo.java`**:

```java
import java.util.function.LongPredicate;

public final class DoublingSearchDemo {
    // Precondition: a != null and sorted nondecreasingly.
    // Returns an index i with a[i] == target, or -1.
    static int exponentialSearch(int[] a, int target) {
        if (a.length == 0) {
            return -1;
        }
        if (a[0] == target) {
            return 0;
        }
        if (a[0] > target) {
            return -1;
        }

        int left = 1;
        long probe = 1;

        // probe uses long; cast to int only after knowing probe < n.
        while (probe < a.length && a[(int) probe] < target) {
            left = (int) probe + 1;
            probe *= 2;
        }

        int right = (int) Math.min(probe, (long) a.length - 1);

        // Binary search in closed index interval [left, right].
        while (left <= right) {
            int mid = left + (right - left) / 2;

            if (a[mid] == target) {
                return mid;
            }
            if (a[mid] < target) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        return -1;
    }

    // Precondition: maxX >= 0; condition is pure (no side effects)
    // and monotonic from false to true on [0, maxX].
    // Returns first qualifying threshold; -1 if none exists.
    static long firstTrueUpTo(long maxX, LongPredicate condition) {
        if (maxX < 0) {
            throw new IllegalArgumentException("maxX must be >= 0");
        }
        if (condition.test(0)) {
            return 0;
        }
        if (maxX == 0) {
            return -1;
        }

        long lastFalse = 0;
        long high = 1;

        // Expand bound rapidly without exceeding maxX or overflowing long.
        while (high < maxX && !condition.test(high)) {
            lastFalse = high;
            high = high > maxX / 2 ? maxX : high * 2;
        }

        // If condition is still false at the maximum bound reached,
        // no true threshold exists in [0, maxX].
        if (!condition.test(high)) {
            return -1;
        }

        long low = lastFalse + 1;
        // Binary search for the first true position.
        while (low < high) {
            long mid = low + (high - low) / 2;
            if (condition.test(mid)) {
                high = mid;
            } else {
                low = mid + 1;
            }
        }
        return low;
    }

    public static void main(String[] args) {
        int[] values = {2, 5, 9, 14, 21, 31, 46, 64, 85, 110, 143};

        System.out.println("Find 2: "
            + exponentialSearch(values, 2));
        System.out.println("Find 46: "
            + exponentialSearch(values, 46));
        System.out.println("Find 143: "
            + exponentialSearch(values, 143));
        System.out.println("Find 32: "
            + exponentialSearch(values, 32));
        System.out.println("Find 1: "
            + exponentialSearch(values, 1));
        System.out.println("Empty array: "
            + exponentialSearch(new int[0], 10));

        System.out.println("First threshold >= 37: "
            + firstTrueUpTo(100, x -> x >= 37));
        System.out.println("Absent in [0,20]: "
            + firstTrueUpTo(20, x -> x >= 37));
        System.out.println("True right at 0: "
            + firstTrueUpTo(100, x -> x >= 0));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac DoublingSearchDemo.java
java DoublingSearchDemo
```

Exact output:

```text
Find 2: 0
Find 46: 6
Find 143: 10
Find 32: -1
Find 1: -1
Empty array: -1
First threshold >= 37: 37
Absent in [0,20]: -1
True right at 0: 0
```

### Output explanation

- `2` is the first element so index `0` is returned immediately.
- `46` sits at index `6` and is found in `[5,8]` after the doubling phase.
- `143` is the last element at index `10`. After probing index `8` with value `85` smaller than target, `probe` doubles to `16`, exceeding `n=11`; the remaining range is `[9,10]`.
- `32` lies between `31` and `46` but is absent from the array; binary search on the bracket returns `-1`. `1` is smaller than the first element so it is also not found.
- For `x>=37` on `[0,100]`, probes `1,2,4,8,16,32` are all false, while `64` is true. The interval guaranteed to hold the first threshold is `[33,64]`; binary search returns `37`.
- Restricting `x` up to `20` leaves no threshold `37` in range, returning `-1`. When true right at `0`, it returns `0`, not `1`.

**Contract note:** the code assumes the array is non-null and sorted nondecreasingly; `firstTrueUpTo` assumes `condition` is non-null, side-effect-free, and monotonic. When those conditions are not guaranteed, validate/normalize input or pick another algorithm. Neither method scans to verify sortedness or true monotonicity itself.

## 5. Finding the first threshold by doubling on a numeric domain

This general variant is very useful for **binary search on the answer**. Suppose a check function `P(x)` on nonnegative integers transitions at most once from **false** to **true** as `x` grows:

```text
x:     0  1  2  3 ... 35 36 | 37 38 39 ... maxX
P(x):  F  F  F  F ...  F  F |  T  T  T ...  T
                              ^
                          sought threshold
```

We want the **smallest** `x` making `P(x)` true, not just any true value. Double `x` until hitting a true milestone:

```text
Check 0: false
Check 1: false
Check 2: false
Check 4: false
Check 8: false
Check 16: false
Check 32: false
Check 64: true

Known for certain: all x <= 32 are false; 64 is true.
Binary search "first true" in [33, 64] -> 37.
```

### Invariant and proof for the threshold-search variant

Once `P(0)=false` is confirmed, set `lastFalse=0`. Each time `P(high)=false`, monotonicity guarantees **all `x<=high` are false**, so we can update `lastFalse=high` before expanding `high`.

When `P(high)=true` is reached, we know:

- All values `x<=lastFalse` are false.
- `high` is already a true position.
- Hence **the first true threshold (if any) lies in `[lastFalse+1,high]`**.

In the binary search loop, set `low=lastFalse+1` and keep `high` as a true bound. For `mid`:

- If `P(mid)=true`, the threshold cannot exceed `mid`; set `high=mid`.
- If `P(mid)=false`, the threshold must exceed `mid`; set `low=mid+1`.

When `low==high`, that is the **first true value**. This is the **lower bound on a monotonic condition** pattern, not searching for an equal value in an array.

### When no threshold exists

If `P(maxX)=false` and `P` is monotonic false→true, all smaller values are also false; there is no answer in the domain, so the function returns `-1`. Without an upper bound `maxX` when the condition could remain false forever, doubling `high` endlessly will never terminate. Thus for infinite spaces, you must have a **mathematical guarantee that a true position eventually exists**, or impose a practical search cap.

In the Java example, `high = high > maxX/2 ? maxX : high*2` avoids `long` overflow and ensures `maxX` is never exceeded. Thereafter, `low+(high-low)/2` avoids adding `low+high` directly when both bounds are very large.

### Monotonicity must be proven, not guessed

For example, if `P(x)` is "with `x` staff, all tasks finish before deadline" and adding staff never reduces capacity, `P` can be monotonic false to true. But if `P(x)` is "total cost equals exact budget", it might hold at a few isolated values and fail elsewhere; `firstTrue` above is invalid there.

Furthermore, each `P(x)` call may be expensive. If one check of `P` costs `T(n)` time, total time must include that cost—never call the whole algorithm `O(log x)` regardless of what the check function does.

## 6. Complexity: how fast is finding the range?

Suppose the first qualifying position (or insertion position of `target` in a sorted array) is `p`, 0-based. The doubling phase probes `1,2,4,...` and takes roughly `O(log(p+1))` checks to reach or pass `p`.

Upon stopping, the remaining bracket has size on the order of `p+1`, so binary search takes another `O(log(p+1))` steps. Both phases together remain **`O(log(p+1))` checks**, aside from tiny inputs handled in constant time.

For a finite array of length `n`, the worst case is **`O(log n)`** when `n>=2`, matching standard binary search asymptotically. When `target` appears very close to the front, the check count ties closer to `p` than `n`, though **it is not guaranteed to always beat** full-array binary search due to constant factors and actual memory reads.

| Task | Asymptotic step count | Auxiliary space |
|---|---|---|
| Expand bound by doubling | `O(log(p+1))` if the position/boundary to pass is `p` | `O(1)` |
| Binary search within bracketed range | `O(log(p+1))` | `O(1)` iterative |
| Entire search on sorted array of length `n` | `O(log n)` worst case | `O(1)` |
| Find first threshold with `P(x)` costing `T` per call | `O(log(q+1))` checks if threshold is at `q` | `O(1)` besides space used by `P` |

If no answer exists, maximum checks depend on the **actual finite upper bound**: `O(log n)` for an array of length `n`, and `O(log(maxX+1))` for `[0,maxX]`. Keep in mind that predicate call count and **actual runtime** differ when evaluating `P` is expensive.

### Why not `O(p)` or `O(n)`?

Scanning linearly to `p` inspects nearly `p` positions. Doubling visits `1,2,4,...,2^k`, so the number of probes is roughly `k` where `2^k≈p`, meaning `k≈log₂p`. Binary search then halves the interval each step. Adding two logarithmic counts remains logarithmic.

However, this assumes **random access to milestone `2^k` at suitable cost**. If data is a sequential stream readable only from the front, reaching larger milestones requires reading every intermediate element; total cost then differs from the analysis above. Never assume "unbounded sequence" means `a[2^k]` is `O(1)` accessible.

## 7. When to use and when not to use?

**Suitable when:**

- There is ordering or a monotonic check function and you need to **bracket a threshold/bound** before narrowing by binary search.
- Probes `1,2,4,...` can be evaluated without linearly scanning the skipped gap.
- No tight upper bound is known, or you want an interval close to where the answer appears.
- Many queries hit near the beginning while the maximum domain size can be huge.

**Do not apply mechanically when:**

- The array is unsorted yet you claim "this probe is small, so all earlier indices are small".
- Condition `P(x)` is non-monotonic, e.g., alternating true–false–true.
- Check `P(x)` has side effects making later checks depend on earlier ones; search proofs break down.
- There is neither a maximum bound nor a guarantee that a true position exists; expansion may never halt.
- Data is strictly sequential-access, so "jumping" still reads every element in between.
- The problem demands **all indices** or the **first index among duplicates**; an arbitrary-index search fulfills only a weaker contract.

When `n` is known and you just need any occurrence in a sorted array, direct binary search is usually shorter and easier to maintain. Doubling pays off when **discovering the bound itself** is a substantive part of the problem.

## 8. Common errors and how to avoid them

| Error | Why it fails | Fix |
|---|---|---|
| Starting at bound `0` and repeatedly doubling | `0*2=0`, never expands | Check index `0` separately, start `probe=1` |
| Reading `a[probe]` before checking `probe<n` | Can throw `ArrayIndexOutOfBoundsException` | Check bounds before access via short-circuit `&&` |
| Using `int probe` and doing `probe*=2` unchecked | Can overflow `int` and produce negative index | Use `long` or clamp bound before doubling |
| Mixing closed and half-open intervals | Off-by-one bounds, skipping first/last element | Write `[left,right]` and `left<=right` clearly |
| Forgetting last milestone confirmed "too small" | Expands properly then narrows wrong range | Save `left` or `lastFalse` after discarding prefix |
| Calling binary search on an unsorted array | Discards valid candidates | Verify order upfront or pick another algorithm |
| Finding an arbitrary match but claiming "first index" | Wrong when duplicates exist | Switch binary phase to lower bound and verify equality |
| Threshold condition is non-monotonic | No invariant preserves the first boundary | Prove monotonicity from the problem contract |
| Missing upper bound or stopping criterion | Can loop forever if condition is always false | Supply `maxX` or prove a threshold exists |
| Arithmetic inside `P(x)` overflows | Check returns wrong truth value despite sound search | Analyze intermediate ranges, widen types, or rewrite comparisons safely |

### Boundary testing

For the sorted-array variant, test: empty array, single element, finding first/last element, value smaller than first, value larger than last, absent value in the middle, negative numbers, all-duplicate arrays, and elements near powers of `2^k`.

For the threshold variant, test: `maxX=0`, true right at `0`, first true at `1` or at `maxX`, first true right on `2^k`, and **no value ever true**. On small domains you can cross-check against a sequential loop finding the smallest threshold and compare against doubling + binary search.

Randomized tests are great for catching implementation bugs; **invariant and monotonicity proofs** remain the foundation guaranteeing correctness for all valid inputs.

## 9. Practice exercises

**Exercise 1 — Locating the range.** Given sorted array `[1,4,7,10,13,16,20,25,31]` and `target=20`. List the indices probed by powers of `2`, the final binary search interval, and the result.

*Reference answer:* probes `1` (value 4), `2` (7), `4` (13), `8` (31); the first three probes are `< 20`, leaving range `[5,8]`. Binary search returns index `6`.

**Exercise 2 — First threshold.** Condition `P(x)=(x>=37)` on `[0,100]`. After probing bounds `1,2,4,8,16,32,64`, what interval holds the first threshold? Why can `0..32` be skipped?

*Answer:* `[33,64]`; because `P(32)=false` and the condition is monotonic, all numbers below `32` are also false.

**Exercise 3 — No solution.** Sorted array `[2,5,8,11,14]`, search for `99`. What is the first doubling probe exceeding the length; what interval remains to check?

*Answer:* probes `1`, `2`, `4`, then doubles to `8>=5`; after probing index `4` with value `14<99`, `left=5`, `right=4`, so the interval is empty and `-1` is returned.

**Exercise 4 — Counterexample.** Why can `[1,100,2,3,50]` not use the rule "if a probe is less than target, discard everything before it" when searching for `100`?

*Hint:* the array is unsorted; a small value at a later probe does not ensure earlier values are small. Prefix-elimination reasoning breaks.

**Exercise 5 — Designing the condition.** A workflow allows allocating at most `maxX` resource units. Define `P(x)` as "with `x` units, the job finishes on time". What real-world properties must hold to find the minimum resources via doubling + binary search?

*Hint:* adding resources must never turn a previously feasible plan infeasible; `P(x)` must be deterministic without depending on test history, and there must be a finite upper bound or guaranteed existence of a solution.

## Key takeaways

**Range discovery by doubling = find a far-enough bound via `1,2,4,8,...`, then pinpoint the answer with binary search.** On a sorted array, be sure discarded prefixes cannot hold `target`. On numeric domains, prove the condition transitions monotonically from **false to true** and keep one false bound and one true bound. Never overlook array bounds, integer overflow, infeasible cases, and the actual cost of each check. When all preconditions are met, the technique finds the answer in **logarithmic** checks.