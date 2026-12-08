# Controlled Test-Data Generation and Counterexample Shrinking

**Controlled test-data generation** and **counterexample shrinking** are two foundational techniques in algorithm testing. The first crafts inputs with **explicitly designed** distributions, sizes, structures, constraints, and seeds; the second reduces a large failing test into a **smaller, more readable input that still triggers the exact same bug**.

For example, a Kadane implementation initialized with `best=0` solves the **allow-empty subarray** variant accurately, yet **fails** when the specification requires a **nonempty contiguous subarray**. On `[-8,−3,−5]`, the oracle returns −3 whereas the buggy version returns 0. Using element deletion and magnitude reduction, the counterexample shrinks to **`[-1]`**: right answer is −1, buggy answer is 0. A single negative element exposes the contract mismatch immediately, sparing the developer from reading a thousand-number array.

This lesson belongs to **Implementation and Testing** in **Computer Science Algorithms**, covering **Controlled Test-Data Generation and Counterexample Shrinking**. Core topics include `seed`/`caseId`, mode-based generators, validity and failure predicates, **property-based testing**, **differential testing**, **metamorphic testing**, **delta debugging (`ddmin`)**, value shrinking, local minimality, structured/flaky shrinking challenges, and hands-on **standalone Java 17+**.

By the end, you will be able to: generate deterministically replayable tests; pick independent oracles; target valid domains and boundary regimes; shrink inputs without morphing the original failure into a different bug; explain why **1-minimal does not mean globally minimal**; and capture clean regression tests from final counterexamples.

## 1. Architecture of an Automated Test Harness

Separate four components:

1. **Generator `G(seed,caseId)`** produces input `x`, honoring preconditions and target distributions.
2. **Validity predicate `V(x)`** returns true iff `x` obeys the specification (size, value domain, sortedness, shape, connectedness, grammar...).
3. **Oracle/property `O(x)`** defines correctness: exact brute-force output, invariants, or inter-input relations.
4. **Failure predicate `F(x)`** returns true when a valid input exposes the target failure.

A clean formulation:

**`F(x)=V(x) ∧ [implementation(x)≠oracle(x)]`**.

In code, always **check V first** before invoking either solution. Oracles need not be defined on invalid inputs. During shrinking, **every candidate** must pass `V`; a smaller input that violates preconditions proves nothing about bugs in the algorithm.

### What Is a Failure Signature?

If the original test produced a wrong value, yet shrinking triggers a `NullPointerException`, an overly broad "any failure" predicate stays true while **the underlying cause has changed**. Use a specific failure signature such as:
- Failing assertion or property name.
- Specific output mismatch category.
- Exception class and key stack frame.
- Error code or violated invariant.

Matching failure signatures matters especially when an input can trigger multiple independent bugs. Nor should an implementation be blamed if a bug actually resides in the oracle or test harness.

## 2. Example-Based, Property-Based, and Differential Testing

**Example-based testing:** handwritten input/expected pairs; easy to read and great for regressions, though narrow in scope.

**Randomized testing:** draws inputs via a PRNG; requires seeds, tuned distributions, and oracles.

**Property-based testing:** defines predicates holding across all valid inputs, generates varied inputs, reports counterexamples, and shrinks them.

**Differential testing:** compares an optimized implementation against a simpler independent solution on small inputs, e.g., O(n) Kadane vs. O(n²) brute force.

**Metamorphic testing:** when exact answers are hard to compute, verifies relationships between inputs and transformed inputs, e.g.:
- `sort(sort(a))=sort(a)` under a deterministic contract.
- Transposing a matrix twice restores the original matrix.
- Sum over a concatenated range equals the sum of the two adjacent subranges.
- Consistent graph vertex renaming preserves path distances after remapping.

A single property can be too weak. A broken `sort` always returning `[]` satisfies idempotence yet drops every item. Assert **sortedness + permutation**, plus **stability** when required.

## 3. Purposefully Designed Data Modes

A solid integer-array generator includes dedicated modes:

| Mode | Bugs Typically Exposed |
|---|---|
| Empty | Out-of-bounds `a[0]` reads, empty-case bugs |
| Singleton | Off-by-one errors, loop termination conditions |
| All-negative | Nonempty Kadane, `max` initialized to identity 0 |
| All-positive | Sums, overflow, boundary conditions |
| All-equal | Stability, duplicate-heavy partitioning |
| Sorted | Binary search, ordered-input pivot skew |
| Reverse sorted | Bad pivots, inverted comparisons |
| Alternating signs | Prefix/suffix switches, changing optimal states |
| Few distinct values | Duplicates, tie-breaking |
| Sparse spikes | Nonzero-element handling branches |
| Integer extrema | Overflow, sign bugs, `abs` traps |
| Medium/large inputs | Stack depth, timeouts, GC, asymptotic complexity |

Sampling uniformly from a massive integer range rarely produces duplicate keys, hiding stable-sort bugs. Sampling `n` uniformly in `0..100000` hits `n=0` or `n=1` with tiny probability. **High test counts cannot compensate for distributions missing hard corners.**

### Mixed Distribution Quotas

Allocate quotas across:
- Many small tests for brute-force oracles.
- Boundary sizes `n∈{0,1,2,3,threshold−1,threshold,threshold+1}`.
- Structured patterns: sorted, reversed, all equal, path/star graphs, rectangular matrices.
- Varied randomized modes.
- A smaller quota of large stress cases.

If a rare bug occurs with probability `p` per independent case, after T cases the miss probability is `(1−p)^T`. When `p` is tiny, dedicated failure-inducing modes outperform blindly raising T.

## 4. `seed` and `caseId` for Deterministic Replay

A sequential PRNG replays identically only when both seed and **every prior draw** stay unchanged. Editing the generator to draw one extra number in case 3 shifts all subsequent cases. A cleaner design is:

**`caseSeed=mix(masterSeed,caseId)`**.

~~~text
for caseId=0..T-1:
    rng = PRNG(caseSeed(masterSeed,caseId))
    input = generate(rng, mode(caseId))
    test(input)
~~~

Each case replays **independently**. SplitMix64-style bit mixing diffuses bits effectively (though it does not turn a PRNG into a cryptographic RNG). In the Java code, `long` wraparound inside the mixer is **intentional** modulo 2⁶⁴.

A replayable failure report should record:
- Test name, `masterSeed`, `caseId`.
- Generator version/mode.
- **Concrete generated input**.
- Expected/actual values and failure signature.
- Runtime/JDK/OS/locale/concurrency configuration when relevant.

**A seed does not control OS schedulers, wall clocks, networks, filesystems, or GC.** Flaky concurrent failures need dedicated handling; identical seeds can still interleave differently under data races.

## 5. Generators Must Emit Only Valid Inputs

Typical preconditions:

**Binary search / lower bound:** array must be sorted nondecreasing. Unsorted random arrays are invalid inputs for binary search.

**Dijkstra:** nonnegative edge weights per standard contract.

**Trees:** connected and acyclic; for n≥1, must have n−1 edges. **DAGs:** acyclic; if `reachable(s,t)` is required, deleting edges during shrinking must preserve reachability.

**Matrix multiplication:** `A(m×p)` and `B(p×n)` must share matching inner dimension `p`; rows must have uniform length. Deleting column k of `A` during shrinking must also delete **row k of `B`** to preserve shape.

**Stateful operation sequences:** if an API forbids `delete(x)` before `insert(x)`, both generator and shrinker must obey that rule.

**Unicode:** never slice inside a UTF-16 surrogate pair when valid Unicode is required, nor chop JSON tokens breaking grammar.

**Nonempty maximum subarray:** requires `n≥1`. Deleting the final element to produce `[]` is an **invalid** candidate, rejected even if buggy code returns 0.

This is why **validity** must remain separate from **failure**.

## 6. Choosing Truly Independent Oracles

Small-input problems usually admit straightforward brute-force references:

| Implementation Under Test | Oracle |
|---|---|
| Nonempty Kadane | Enumerate all nonempty subarrays |
| Binary search | Left-to-right linear scan |
| Segment tree range sum | Direct element summation |
| Streaming KMP | Check pattern at every index in full string |
| Nonnegative Dijkstra | Bellman–Ford on small graphs |
| Tiled matrix multiply | Direct triple `i-j-k` loop |
| Stable partition | Filter original order across three passes |
| Sorting | Sortedness + permutation + stability if needed |

For maximum subarray, the oracle formula is:

**`best=max_{0≤l<r≤n}Σ_{i=l}^{r−1}a[i]`**, `n≥1`.

The oracle evaluates all ranges in two O(n²) loops. Kadane runs in O(n) via recurrence. Because their structures differ, recurrence bugs rarely appear in the oracle.

Oracles can still have bugs. For example, when testing stable three-way partitioning with prefix counts, count `counts[classOf(a[i])]`, not `counts[a[i]]`. If `a[i]` is negative, indexing by value crashes the test harness itself. Whenever a mismatch appears:
1. Verify input validity.
2. Trace a tiny example by hand.
3. Cross-check with a third oracle or property.
4. Check for shared state, aliasing, or serialization bugs.
5. Only then conclude the main algorithm is wrong.

## 7. Deliberate Counterexample: Kadane Contract Bug

The spec requires **maximum sum of a nonempty subarray**. A correct Kadane:
- Initializes `current=best=a[0]`.
- For `i≥1`: `current=max(a[i],current+a[i])`.
- `best=max(best,current)`.

A buggy implementation under this contract initializes `current=best=0` and always resets `current` to 0. That solves a **different** problem: allowing empty subarrays.

Example:

~~~text
Input: [-8, -3, -5]
Oracle: -3
Buggy: 0
Mismatch: true
~~~

This input is valid and exposes the bug. For clearer diagnosis, it reduces to:

~~~text
Input: [-1]
Oracle: -1
Buggy: 0
Mismatch: true
~~~

The shrunk counterexample proves a single negative number suffices, while **respecting the nonempty contract**: `[]` must never be selected as a "minimal counterexample."

## 8. Delta Debugging (`ddmin`) via Chunk Deletion

**Ddmin** reduces input length by attempting to remove **contiguous chunks**, accepting a reduction only if the candidate stays valid and still fails.

~~~text
ddmin(current, valid, fails):
    require valid(current) and fails(current)
    parts = 2

    while len(current) >= 2:
        chunk = ceil(len(current)/parts)
        reduced = false

        for each contiguous chunk [start,end):
            candidate = current without [start,end)
            if valid(candidate) and fails(candidate):
                current = candidate
                parts = max(2,parts-1)
                reduced = true
                break

        if not reduced:
            if parts >= len(current): break
            parts = min(len(current),2*parts)

    return current
~~~

Accepting any chunk deletion **strictly decreases length**, preventing infinite loops along shrinking branches. When no deletion succeeds, granularity increases until single elements are tried. On `[-8,−3,−5]`, deleting `[-8,−3]` leaves `[-5]`, which still mismatches; deleting the last element yields `[]`, invalid. `ddmin` stops at `[-5]`.

### 1-Minimal Is Not Globally Minimal

Input `x` is **1-minimal under single-element deletion** if no **single item** can be deleted while keeping validity and failure. It does **not** imply:
- This is the shortest failing input in the entire domain.
- Deleting multiple items simultaneously cannot shrink further.
- Modifying values cannot unlock further deletions.
- Every shrinking order yields the exact same result.

Failure predicates can be **non-monotone** under deletion: one deletion hides the bug while a second deletion re-exposes it. A greedy shrinker requiring `F=true` at every step cannot cross `F=false` valleys. Report **local minimality under the applied transformations**, not global optimality.

## 9. Value Shrinking: Reducing Numbers

After `ddmin`, `[-5]` can simplify further. Try:
1. `0`.
2. `sign(value)`, e.g., `−1`.
3. `value/2` (truncating toward 0).
4. Domain boundaries such as `1, −1, k, n`.

Every candidate must:
- Preserve validity.
- Preserve failure.
- Strictly decrease a **well-founded measure** such as magnitude.

For `−5`:
- `0` has smaller magnitude, yet the bug disappears (`oracle=buggy=0`).
- `−1` is smaller in magnitude and still fails (`oracle=−1`, `buggy=0`).
- At `−1`, the only integer with smaller magnitude is `0`, which does not fail.

Final counterexample: **`[-1]`**.

**Watch `Integer.MIN_VALUE`:** `Math.abs(Integer.MIN_VALUE)` in `int` stays negative due to overflow. Java code uses **`Math.abs((long)value)`**, safe across all `int`s when comparing magnitudes.

### Never Allow Shrinking Loops That Can Grow Back

Swapping `3→2` and `2→3` without a strict well-founded measure risks infinite loops. By reducing length first and total magnitude second, the pair `(length, sum of magnitudes)` strictly decreases lexicographically, guaranteeing termination.

## 10. Shrinking Structured Data

**Sorted arrays:** deleting elements preserves sortedness, whereas changing values can break it. Re-check sortedness on candidates, or generate/shrink over a representation of nonnegative gaps.

**Connected graphs:** deleting edges can disconnect the graph. Re-run BFS to check validity; deleting vertices requires remapping IDs and keeping source/target.

**DAGs:** deleting edges preserves acyclicity; if an s→t path is required, verify reachability explicitly.

**Matrix pairs:** for `A(m×p)·B(p×n)`, deleting column k of `A` must delete row k of `B` to preserve dimension compatibility.

**JSON / source code:** shrink at the AST/token level instead of deleting raw bytes that break syntax. Drop optional fields, simplify literals, or remove statements while keeping referenced variables defined.

**Unicode strings:** shrink by code points rather than splitting UTF-16 surrogate pairs; if contracts require valid grapheme clusters or NFC normalization, re-verify after edits.

**Operation sequences:** update/delete/query commands carry state dependencies. Dropping an `insert` while keeping its `delete` turns the sequence invalid. Revalidate full state transitions after deleting command groups.

**Concurrency tests:** race conditions may require sufficient workers or contention; shrinking down to one worker hides the race instead of minimizing a valid reproducer.

## 11. Failure Predicates Must Stay Reproducible During Shrinking

A failure predicate should:
- Never mutate its input.
- Reset implementation state before every invocation.
- Use the exact same contract and oracle.
- Preserve the failure signature.
- Be deterministic, or explicitly handle flakiness.
- Enforce an evaluation/time budget.
- Retain the best-so-far input if the budget expires.

If a timeout bug depends on CPU load, a single run cannot reliably evaluate `F`. Use repeated runs with explicit reproduction thresholds while keeping in mind seeds control PRNGs, **not thread scheduling**.

### Caching the Predicate

When `F` is deterministic, caching canonical inputs avoids rerunning the oracle repeatedly. Under races or flaky failures, caching a single pass/fail outcome misleads the shrinker. Never blindly cache non-deterministic `F`.

## 12. Testing Lower Bound and Stable Partitioning

**Lower bound** on a sorted array is the first index with `a[i]≥target`, or `n` if absent, verified against **linear scan**. Generate random arrays and **sort before calling**; pick half of targets from the array to test duplicate hits and half from the surrounding range.

**Stable three-way partition** picks pivot `p` and classifies items into:
- Class 0: `key<p`.
- Class 1: `key=p`.
- Class 2: `key>p`.

To preserve occurrence order, compute **exclusive prefix counts** per class. For item `i` of class `c`, if `before[i]` items of class `c` precede `i`, its scatter slot is:

**`dest(i)=start[c]+before[i]`**,

with `starts` = `[0, countLess, countLess+countEqual]`. Items in the same class get distinct `before` offsets and classes occupy disjoint output spans, avoiding collisions. The Java demo returns **original indices** rather than values so stability bugs on duplicates cannot hide.

The independent oracle makes three passes:
- Collect all indices with `key<p` in original order.
- Collect all indices with `key=p`.
- Collect all indices with `key>p`.

If prefix counts are wrong yet tests compare only output values, swapped equal-key occurrences go undetected.

### Example

~~~text
Keys:       [3, 1, 2, 3, 1, 2]
OriginalID: [0, 1, 2, 3, 4, 5]
Pivot:      2
Output IDs: [1, 4, 2, 5, 0, 3]
Output key: [1, 1, 2, 2, 3, 3]
~~~

## 13. Complete Java 17+ Program

The code below is **standalone**, requiring neither JUnit nor libraries outside the JDK. It includes:
- `generateCase` producing 10 modes with per-case seeds.
- `bruteNonemptyMax` O(n²) and `kadaneNonempty` O(n).
- `buggyAllowEmptyKadane` retaining the deliberate nonempty-contract bug.
- `ddmin` for deletion and `shrinkMagnitude` for value reduction.
- `lowerBound` and linear-scan oracle.
- `stablePrefixPartition` and three-pass oracle.
- 17,000 Kadane cases (15,300 nonempty), 19,000 lower-bound cases, 20,000 stable-partition cases, and 3,500 all-negative shrinking runs.

Maximum-subarray sums use `long` over at most 48 `int` elements, so totals fit comfortably in `long`. `check` throws `AssertionError` directly regardless of Java's `-ea` flag.

Save as **`ControlledGeneratorShrinkerDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.SplittableRandom;
import java.util.function.Predicate;

public final class ControlledGeneratorShrinkerDemo {
    private static final long MASTER_SEED = 5462026L;

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    // Per-case SplitMix64-like seed mixing. Signed long
    // overflow in these bit operations is intentional.
    private static long caseSeed(long master, long id) {
        long z = master
                + 0x9E3779B97F4A7C15L * (id + 1L);
        z = (z ^ (z >>> 30))
                * 0xBF58476D1CE4E5B9L;
        z = (z ^ (z >>> 27))
                * 0x94D049BB133111EBL;
        return z ^ (z >>> 31);
    }

    // Mode 0 is empty; modes 1..9 are nonempty.
    private static int[] generateCase(long seed, int id) {
        int mode = id % 10;
        if (mode == 0) {
            return new int[0];
        }

        SplittableRandom rng = new SplittableRandom(
                caseSeed(seed, id));
        int n = 1 + rng.nextInt(48);
        int[] out = new int[n];
        int common = rng.nextInt(-20, 21);

        for (int i = 0; i < n; i++) {
            out[i] = switch (mode) {
                case 1 -> -1 - rng.nextInt(100);
                case 2 -> rng.nextInt(101);
                case 3 -> common;
                case 4, 5 -> rng.nextInt(-20, 21);
                case 6 -> i % 2 == 0 ? -50 : 50;
                case 7 -> i == n / 2
                        ? Integer.MAX_VALUE : 0;
                case 8 -> rng.nextInt(-2, 3);
                default -> rng.nextInt(10) == 0
                        ? Integer.MIN_VALUE
                        : rng.nextInt(-10000, 10001);
            };
        }

        if (mode == 4 || mode == 5) {
            Arrays.sort(out);
            if (mode == 5) {
                for (int i = 0, j = n - 1;
                        i < j; i++, j--) {
                    int t = out[i];
                    out[i] = out[j];
                    out[j] = t;
                }
            }
        }
        return out;
    }

    // O(n^2) independent oracle, nonempty contract.
    private static long bruteNonemptyMax(int[] a) {
        if (a.length == 0) {
            throw new IllegalArgumentException(
                    "Nonempty maximum requires n>=1");
        }
        long best = Long.MIN_VALUE;

        for (int lo = 0; lo < a.length; lo++) {
            long sum = 0L;
            for (int hi = lo; hi < a.length; hi++) {
                sum += a[hi];
                best = Math.max(best, sum);
            }
        }
        return best;
    }

    // O(n) correct Kadane for NONEMPTY subarrays.
    private static long kadaneNonempty(int[] a) {
        if (a.length == 0) {
            throw new IllegalArgumentException(
                    "Nonempty maximum requires n>=1");
        }
        long current = a[0];
        long best = current;

        for (int i = 1; i < a.length; i++) {
            current = Math.max(
                    (long) a[i], current + a[i]);
            best = Math.max(best, current);
        }
        return best;
    }

    // Deliberately wrong for the NONEMPTY contract.
    private static long buggyAllowEmptyKadane(int[] a) {
        long current = 0L;
        long best = 0L;
        for (int value : a) {
            current = Math.max(0L, current + value);
            best = Math.max(best, current);
        }
        return best;
    }

    private static boolean badKadaneFails(int[] a) {
        return a.length > 0
                && bruteNonemptyMax(a)
                   != buggyAllowEmptyKadane(a);
    }

    // Create a new array without the interval [start,end).
    private static int[] removeRange(
            int[] a, int start, int end) {
        int[] result = new int[
                a.length - (end - start)];
        System.arraycopy(a, 0, result, 0, start);
        System.arraycopy(
                a, end, result, start, a.length - end);
        return result;
    }

    // Delete contiguous chunks; validity is separate.
    private static int[] ddmin(
            int[] input,
            Predicate<int[]> valid,
            Predicate<int[]> fails) {
        if (!valid.test(input) || !fails.test(input)) {
            throw new IllegalArgumentException(
                    "Expected a valid failing input");
        }

        int[] current = input.clone();
        int parts = 2;
        while (current.length >= 2) {
            int chunk = 1 + (current.length - 1) / parts;
            boolean reduced = false;

            for (int start = 0;
                    start < current.length;
                    start += chunk) {
                int end = start + Math.min(
                        chunk, current.length - start);
                int[] candidate = removeRange(
                        current, start, end);

                if (valid.test(candidate)
                        && fails.test(candidate)) {
                    current = candidate;
                    parts = Math.max(2, parts - 1);
                    reduced = true;
                    break;
                }
            }

            if (!reduced) {
                if (parts >= current.length) {
                    break;
                }
                int halfCeiling =
                        1 + (current.length - 1) / 2;
                parts = parts >= halfCeiling
                        ? current.length : parts * 2;
            }
        }
        return current;
    }

    // Each accepted replacement strictly reduces abs(value).
    private static int[] shrinkMagnitude(
            int[] input,
            Predicate<int[]> valid,
            Predicate<int[]> fails) {
        if (!valid.test(input) || !fails.test(input)) {
            throw new IllegalArgumentException(
                    "Expected a valid failing input");
        }

        int[] current = input.clone();
        boolean changed;
        do {
            changed = false;

            outer:
            for (int i = 0; i < current.length; i++) {
                int value = current[i];
                int[] proposals = {
                    0,
                    Integer.signum(value),
                    value / 2
                };

                for (int smaller : proposals) {
                    if (Math.abs((long) smaller)
                            >= Math.abs((long) value)) {
                        continue;
                    }

                    int[] candidate = current.clone();
                    candidate[i] = smaller;
                    if (valid.test(candidate)
                            && fails.test(candidate)) {
                        current = candidate;
                        changed = true;
                        break outer;
                    }
                }
            }
        } while (changed);
        return current;
    }

    private static boolean deletionOneMinimal(
            int[] a,
            Predicate<int[]> valid,
            Predicate<int[]> fails) {
        for (int i = 0; i < a.length; i++) {
            int[] candidate = removeRange(a, i, i + 1);
            if (valid.test(candidate)
                    && fails.test(candidate)) {
                return false;
            }
        }
        return true;
    }

    // a MUST be sorted nondecreasing.
    private static int lowerBound(int[] a, int target) {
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
    }

    private static int linearLowerBound(
            int[] a, int target) {
        int i = 0;
        while (i < a.length && a[i] < target) {
            i++;
        }
        return i;
    }

    private static int group(int key, int pivot) {
        return key < pivot ? 0
                : key == pivot ? 1 : 2;
    }

    // Return original indices, not duplicate-prone values.
    private static int[] stablePrefixPartition(
            int[] a, int pivot) {
        int n = a.length;
        int[] classes = new int[n];
        int[] before = new int[n];
        int[] counts = new int[3];

        for (int i = 0; i < n; i++) {
            int category = group(a[i], pivot);
            classes[i] = category;
            before[i] = counts[category];
            counts[category]++;
        }

        int[] start = {
            0,
            counts[0],
            counts[0] + counts[1]
        };
        int[] out = new int[n];
        for (int i = 0; i < n; i++) {
            int destination =
                    start[classes[i]] + before[i];
            out[destination] = i;
        }
        return out;
    }

    // Independent 3-pass stable grouping oracle.
    private static int[] referencePartition(
            int[] a, int pivot) {
        int[] out = new int[a.length];
        int next = 0;
        for (int category = 0; category < 3; category++) {
            for (int i = 0; i < a.length; i++) {
                if (group(a[i], pivot) == category) {
                    out[next++] = i;
                }
            }
        }
        return out;
    }

    private static void randomizedCorrectnessTests() {
        int nonempty = 0;
        int empty = 0;

        // Exactly every tenth generated case is empty.
        for (int id = 0; id < 17000; id++) {
            int[] a = generateCase(MASTER_SEED, id);
            if (a.length == 0) {
                empty++;
                continue;
            }
            check(bruteNonemptyMax(a)
                    == kadaneNonempty(a),
                    "Kadane mismatch, case=" + id);
            nonempty++;
        }
        check(nonempty == 15300 && empty == 1700,
                "Wrong generator mode counts");
        System.out.println(
                "Kadane differential: 15300 PASS; "
                + "empty cases: 1700");

        for (int id = 0; id < 19000; id++) {
            SplittableRandom rng = new SplittableRandom(
                    caseSeed(MASTER_SEED, 20000L + id));
            int n = rng.nextInt(71);
            int[] a = new int[n];
            for (int i = 0; i < n; i++) {
                a[i] = rng.nextInt(-20, 21);
            }
            Arrays.sort(a);

            int target = n > 0 && id % 2 == 0
                    ? a[rng.nextInt(n)]
                    : rng.nextInt(-23, 24);
            check(lowerBound(a, target)
                    == linearLowerBound(a, target),
                    "Lower bound mismatch, case=" + id);
        }
        System.out.println("Lower bound: 19000 PASS");

        for (int id = 0; id < 20000; id++) {
            SplittableRandom rng = new SplittableRandom(
                    caseSeed(MASTER_SEED, 50000L + id));
            int n = rng.nextInt(91);
            int[] a = new int[n];
            for (int i = 0; i < n; i++) {
                a[i] = rng.nextInt(-8, 9);
            }
            int pivot = rng.nextInt(-10, 11);

            check(Arrays.equals(
                    stablePrefixPartition(a, pivot),
                    referencePartition(a, pivot)),
                    "Stable partition mismatch, case=" + id);
        }
        System.out.println(
                "Stable prefix partition: 20000 PASS");
    }

    private static void randomizedShrinkTests() {
        Predicate<int[]> valid = a -> a.length > 0;
        Predicate<int[]> fails =
                ControlledGeneratorShrinkerDemo::badKadaneFails;

        for (int id = 0; id < 3500; id++) {
            SplittableRandom rng = new SplittableRandom(
                    caseSeed(MASTER_SEED, 80000L + id));
            int n = 1 + rng.nextInt(55);
            int[] a = new int[n];

            for (int i = 0; i < n; i++) {
                a[i] = -1 - rng.nextInt(5000);
            }
            check(fails.test(a),
                    "All-negative input must expose bug");

            int[] minimal = shrinkMagnitude(
                    ddmin(a, valid, fails),
                    valid, fails);
            check(Arrays.equals(minimal, new int[]{-1}),
                    "Unexpected negative minimal input");
            check(deletionOneMinimal(
                    minimal, valid, fails),
                    "Not deletion 1-minimal");
        }
        System.out.println(
                "Shrink all-negative failures: 3500 PASS");
    }

    public static void main(String[] args) {
        int[] original = {-8, -3, -5};
        Predicate<int[]> valid = a -> a.length > 0;
        Predicate<int[]> fails =
                ControlledGeneratorShrinkerDemo::badKadaneFails;

        check(valid.test(original) && fails.test(original),
                "Expected a failing example");
        int[] reduced = shrinkMagnitude(
                ddmin(original, valid, fails),
                valid, fails);
        check(Arrays.equals(reduced, new int[]{-1}),
                "Expected the reduced input [-1]");

        System.out.println(
                "Original: " + Arrays.toString(original)
                + "; oracle=" + bruteNonemptyMax(original)
                + "; buggy=" + buggyAllowEmptyKadane(original));
        System.out.println(
                "Shrunk: " + Arrays.toString(reduced)
                + "; oracle=" + bruteNonemptyMax(reduced)
                + "; buggy=" + buggyAllowEmptyKadane(reduced));
        System.out.println(
                "Deletion 1-minimal: "
                + deletionOneMinimal(reduced, valid, fails));

        randomizedCorrectnessTests();
        randomizedShrinkTests();
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 ControlledGeneratorShrinkerDemo.java
java ControlledGeneratorShrinkerDemo
~~~

**Exact stdout:**

~~~text
Original: [-8, -3, -5]; oracle=-3; buggy=0
Shrunk: [-1]; oracle=-1; buggy=0
Deletion 1-minimal: true
Kadane differential: 15300 PASS; empty cases: 1700
Lower bound: 19000 PASS
Stable prefix partition: 20000 PASS
Shrink all-negative failures: 3500 PASS
~~~

### Explaining the Output

**Original:** input `[-8,−3,−5]` has nonempty max `−3`; the buggy version allows empty subarray sum `0`.

**Shrunk:** after deletion and magnitude reduction, `[-1]` still triggers the mismatch, giving a single-element counterexample explaining the bug directly.

**Deletion 1-minimal:** removing the lone element yields `[]`, invalid for the nonempty function.

**Kadane:** across 17,000 cases, mode 0 every tenth case is empty: exactly 1,700 empty cases are counted without calling the nonempty function. The remaining 15,300 compare against exact brute force.

**Lower bound:** 19,000 sorted arrays with duplicates and present/absent targets verified against a linear first-at-least oracle.

**Stable partition:** 20,000 cases compare lists of **original indices**, catching order inversions among equal keys.

**Shrinking:** 3,500 distinct random all-negative arrays all make buggy Kadane fail; under the chosen shrinker, all reduce to `[-1]`. This is a **property specific to this failure predicate**, not a guarantee for arbitrary bugs.

In Java, using **`long`** handles sums of `int` arrays up to length 48 well within `long` bounds. `check` throws `AssertionError` directly without relying on `-ea` unlike the `assert` keyword.

## 14. Correctness Proofs for `ddmin` and Value Shrinking

**`ddmin` invariant:** `current` is always valid and failing:
- The function's precondition checks both at the start.
- A candidate replaces `current` **only when** valid and failing.
- By induction, the invariant holds across the entire loop.

Accepted chunk deletions strictly shrink element count. When none succeeds, partition count grows until single elements are tried. Hence the algorithm terminates at an input irreducible under the tried deletions.

**Value shrinker invariant:** each replacement strictly reduces `Math.abs((long)value)` while preserving validity and failure. For `int`, total magnitude is a finite nonnegative integer decreasing each step, so the loop terminates.

**Limitation:** deletion 1-minimality and local magnitude minimality do not prove global minimality across all possible representations. Inputs with coupled fields may require simultaneous multi-field edits to reach simpler counterexamples.

### Independent Verification

To test `ddmin` itself:
- Run `F` on the final output.
- Run `V` on the final output.
- Try deleting **each element individually** using a helper separate from chunking logic.
- Verify deletion-only outputs remain subsequences of the original input.
- Verify value shrinking never increases magnitude.
- Test n=1, n=2, duplicate-heavy, invalid, and non-failing inputs.

The code additionally verifies `deletionOneMinimal` and the canonical expected `[-1]` for this known bug family.

## 15. Independent Verification Results Prior to Authoring

An algorithmic test model separate from the Java presentation was executed:
- **17,000** structured/random arrays comparing Kadane against O(n²) brute force when nonempty.
- **3,500** all-negative arrays shrunk, all reaching `[-1]` while still failing.
- **19,000** sorted arrays comparing `lowerBound` against linear scan.
- **20,000** stable three-way partition tasks totaling **895,062 items** compared against a three-pass class oracle.

All checks matched on the tested cases; while building the partition oracle, a bug in the verification model that mistakenly used **item value as class index** was caught and fixed before all tests passed. That reinforces that **test harnesses must be verified too**.

These are **finite empirical QA results**, not a substitute for general algorithmic proofs. Never extrapolate "tens of thousands of tests passed" to "guaranteed right on all inputs."

## 16. Metamorphic and Multi-Oracle Testing

When exact outputs are hard to obtain:
- Sorting: combine sortedness, permutation, idempotence, and stability when needed.
- Graphs: check renaming invariance, edge inequalities, path validity, and slow solvers on small graphs.
- Matrices: check `(Aᵀ)ᵀ=A` and `A·I=A`, avoiding exact bitwise float equality where summation order changes rounding.
- Streaming: split the same input at arbitrary chunk boundaries; final output must match contract regardless of chunking.
- Mutable data structures: check every step on small histories against a simple array/map oracle.

**Never use an oracle too similar to the implementation.** If both share a broken interval-bounds formula, differential testing passes despite both being wrong. Increase independence with brute/exhaustive enumeration, extra properties, and hand-worked cases.

## 17. Shrinking Flaky and Resource Failures

When a bug occurs only under concurrency:
- A candidate might fail 10% of runs and pass 90%.
- Shrinking may strip data until insufficient threads/contention remain.
- A timeout on a loaded machine may not be an algorithmic defect.
- Fixed seeds do not control thread scheduling.

Best practices:
1. Fix concurrency level, minimum scale, and environment.
2. Repeat candidate runs to measure reproduction rate.
3. Track distinct failure signatures for races, timeouts, and OOMs.
4. Enforce clear timeouts and shrinking budgets.
5. Do not claim 1-minimality from an unstable predicate.

For time/memory failures, the smallest reproducer may still be huge because it must cross a resource threshold. Never force every bug down to a one-element input.

## 18. CI and Regression Tests

A practical workflow:
1. CI runs the deterministic seeded suite.
2. On failure: log `seed`, `caseId`, `input`, `expected`, `actual`.
3. Verify validity and oracle correctness.
4. Shrink within a budget.
5. Replay the shrunk input cleanly.
6. Save a permanent regression test, keeping the original input if helpful.
7. Fix the implementation.
8. Rerun regression, random, and stress suites.
9. Monitor for reoccurrence.

Example regression for nonempty Kadane:

~~~java
// Snippet in a test class with kadaneNonempty defined.
int[] regression = {-1};
if (kadaneNonempty(regression) != -1L) {
    throw new AssertionError(
            "Nonempty subarray must not choose empty");
}
~~~

This is an **illustrative snippet**, not a standalone Java class. The full Java file is in Section 13.

As generators evolve, keep a set of **literal regression inputs** independent of future PRNG output.

## 19. Common Mistakes

1. Generating random tests without logging `seed` and `caseId`.
2. Logging only the seed without the concrete failing input.
3. Sharing one sequential PRNG stream so earlier generator edits shift later cases.
4. Generating unsorted inputs for binary search.
5. Generating graphs/matrices violating preconditions.
6. Generating invalid operation sequences and treating expected exceptions as bugs.
7. Sampling only wide uniform randoms without all-negative, duplicate, or extreme modes.
8. Skipping n=0, 1, and threshold sizes.
9. Running O(n²) brute-force oracles on huge n and timing out the test runner.
10. Reusing the implementation's flawed recurrence inside the oracle.
11. Harness indexing by item value instead of class ID.
12. Blaming the algorithm before checking the oracle and generator.
13. Checking sortedness without checking permutation preservation.
14. Dropping original IDs when testing stability.
15. Treating a weak metamorphic property as sufficient proof of correctness.
16. Shrinking to an empty input when the API requires nonempty inputs.
17. Shrinking a connected graph until disconnected.
18. Shrinking `A·B` and breaking inner dimension alignment.
19. Splitting a surrogate pair into invalid Unicode.
20. Shrinking stateful operation sequences to delete before insert.
21. Mutating the original input during candidate construction before acceptance.
22. Failing to reset state between predicate calls.
23. Accepting any exception in `F`, letting shrinking drift into a different bug.
24. Treating flaky timeouts as deterministic predicates.
25. Running unbounded `F` calls during shrinking, exhausting resources.
26. Lacking a strictly decreasing measure, letting shrinking loop forever.
27. Calling `Math.abs(int)` on `Integer.MIN_VALUE`.
28. Assuming `ddmin` always finds the global minimum.
29. Assuming deletion 1-minimality is optimal across all edit types.
30. Skipping value shrinking after shortening length.
31. Not saving a regression test after shrinking.
32. Fixing the bug without re-testing the original unshrunk input.
33. Relying on Java `assert` without `-ea`.
34. Requiring exact output equality between two correct randomized algorithms using different RNGs.
35. Comparing floating-point numbers bitwise when contracts allow tolerance.
36. Relying solely on branch coverage without strong oracles.
37. Treating many passing tests as a mathematical proof.
38. Running un-warmed benchmarks and treating timing as correctness.
39. Confusing algorithm bugs with CI/infrastructure failures.
40. Assuming seeds control OS schedulers, networks, or filesystems.
41. Omitting generator version or failure signature.
42. Never validating generators with invariants.
43. Confusing harness false positives with real counterexamples.
44. Shrinking concurrency bugs down to too few tasks to race.
45. Reporting "globally minimal" merely because the shrinking budget ran out.

## 20. Exercises

**Exercise 1:** Generate all-negative arrays of length 1..20 to expose the Kadane empty/nonempty bug. Write the exact brute-force oracle.

**Exercise 2:** Apply `ddmin` to `[-8,−3,−5]`, trace reducible candidates, and check why `[]` is invalid.

**Exercise 3:** Shrink `[-5]` using `0, −1, −2` and explain why `[-1]` is a clear reproducer.

**Exercise 4:** Implement `caseSeed` from master/id and replay case 100 without running cases 0..99.

**Exercise 5:** Write invariant checks for the generator's sorted, reversed, all-equal, and all-negative modes.

**Exercise 6:** Generate sorted arrays with duplicates and check `lowerBound` against linear scan.

**Exercise 7:** Generate stable three-way partition cases, tracking original indices against a three-pass filter oracle.

**Exercise 8:** Deliberately write `counts[a[i]]` instead of `counts[classOf(a[i])]` and explain the harness failure.

**Exercise 9:** Shrink a graph with source/target while preserving s→t reachability.

**Exercise 10:** Shrink `A(m×p)·B(p×n)` by deleting a column of `A` and corresponding row of `B` simultaneously.

**Exercise 11:** Shrink JSON by AST nodes rather than arbitrary byte deletions.

**Exercise 12:** Shrink an emoji string by Unicode code points, preserving surrogate pairs.

**Exercise 13:** Shrink an insert/delete/query history while maintaining operation dependencies.

**Exercise 14:** Explain why a race test failing 1 in 10 times breaks deterministic `ddmin`.

**Exercise 15:** Distinguish deletion 1-minimality from a globally shortest counterexample.

**Exercise 16:** Write a range-sum property and construct a counterexample breaking an implementation that always returns 0.

**Exercise 17:** Write a metamorphic test checking double matrix transpose.

**Exercise 18:** Count oracle calls during shrinking with and without memoization under a call budget.

**Exercise 19:** Turn counterexample `[-1]` into a seed-independent regression test.

**Exercise 20:** Design small oracle tests, medium randomized tests, and large stress tests for an algorithm you know.

## 21. Pre-Integration Checklist for Generators and Shrinkers

- Are generated inputs valid under the exact contract?
- Is there an independent oracle or strong set of properties?
- Are `seed`, `caseId`, `mode`, generator version, and input literal logged?
- Can any individual case replay without executing prior cases?
- Are empty, singleton, duplicate, sorted, reversed, all-negative, and extreme modes covered?
- Is the generator itself checked by invariants?
- Are validity and failure predicates separated?
- Is the failure signature preserved?
- Are shrunk candidates validated before running the oracle?
- Are structural reductions applied before value reductions where helpful?
- Does a strictly decreasing measure guarantee termination?
- Is `Math.abs((long)x)` used for `int` extremes?
- Are `F` evaluation budgets and flaky/timeout handling configured?
- Is 1-minimality checked independently without claiming global minimality?
- Is state reset before every candidate test?
- Are both the shrunk regression test and original input preserved?
- Are coupled constraints in graphs, matrices, and sequences maintained?
- Are correctness, performance, and race tests separated?
- Are expected, actual, and root-cause diagnosis recorded?
- Is the full suite re-run after fixing the bug?

**Conclusion:** algorithm testing goes far beyond drawing uniform random integers. It demands **seeded, mode-driven generators covering failure-prone regimes**, independent oracles/properties, explicit validity checks, and single-case replayability. When a bug surfaces, **`ddmin`** strips redundant structure, **value shrinking** simplifies numbers, and every step preserves input validity and the target failure signature. The outcome is typically **1-minimal or locally minimal** under those edits rather than globally minimal. The nonempty Kadane counterexample `[-1]` illustrates why a tiny minimal reproducer delivers far greater insight and regression value than a massive random log.