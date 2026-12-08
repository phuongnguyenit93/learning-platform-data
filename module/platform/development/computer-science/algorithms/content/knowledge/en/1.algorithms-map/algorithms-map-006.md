# Algorithm Correctness, Efficiency, and Resource Limits

A useful algorithm must answer three questions: **is the result correct, how much effort does it take to produce the result, and can it run within practical limits?** These three questions are interconnected yet must be evaluated separately. A very fast algorithm that returns the wrong result is useless; a mathematically correct algorithm that consumes too much time or memory may also fail to solve the problem.

In the algorithms learning map, this is the set of criteria used to **read, compare, choose, and verify** any solution. We will use the problem of finding a value in an array to clearly examine each criterion.

## 1. Stating the Problem and Input–Output Contract

Before asking how fast an algorithm is, determine precisely:

- **Input:** what data, what size, can it be empty or contain duplicate values?
- **Precondition:** what must the data necessarily satisfy, such as the array being sorted in ascending order?
- **Output and postcondition:** what returned result is considered correct?
- **Constraints:** time limit, memory limit, integer magnitude, query count, I/O format, and execution environment.

For example, with array `[2, 5, 9, 13, 21, 34]` and target value `21`, the result `4` is the correct 0-based index. If not found, return `-1`. If the array contains duplicate elements, the contract must clarify whether to **return any matching index** or the **first index**; the two requirements lead to different implementations.

Do not arbitrarily assume a condition not guaranteed by the problem statement. Binary search is only correct on a sequence **sorted according to the same comparison order** used by the algorithm.

## 2. Correctness: Right Result and Guaranteed Termination

A solution is considered **totally correct** when, for every input satisfying the precondition:

1. If the algorithm terminates, the output satisfies the postcondition (**partial correctness**).
2. The algorithm **actually terminates** after a finite number of steps.

Both halves matter: an infinite loop does not become correct merely because its intermediate states look reasonable.

### A Verifiable Way to Reason

For iterative programs, a key tool is the **loop invariant**: a statement that always holds at the start of every iteration. Prove it in three steps:

1. **Initialization:** the invariant holds before the first iteration.
2. **Maintenance:** if it holds at the start of an iteration, after executing the loop body it still holds for the next iteration.
3. **Termination:** when the loop condition becomes false, combine the invariant with the termination state to deduce that the result meets the requirement.

To prove a loop terminates, you typically identify a non-negative quantity (such as the length of the remaining interval) that **strictly decreases** on every iteration that does not return a result.

For recursion, the analogous perspective is: there is a **base case**, subsequent calls move strictly closer to that base case, and combining subproblem results remains valid. Mathematical induction is commonly used to prove the correctness of recursive algorithms.

### Runnable Java 17+ Example

The following program provides two search methods. `linearSearch` does not require a sorted array; `binarySearch` requires an ascending or non-decreasing array. Both return any matching index, or `-1` when not found.

```java
public final class SearchQuality {
    static int linearSearch(int[] a, int target) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] == target) {
                return i;
            }
        }
        return -1;
    }

    // Precondition: a != null and a is sorted in non-decreasing order.
    static int binarySearch(int[] a, int target) {
        int left = 0;
        int right = a.length; // Search interval is [left, right).

        while (left < right) {
            int mid = left + (right - left) / 2;

            if (a[mid] < target) {
                left = mid + 1;
            } else if (a[mid] > target) {
                right = mid;
            } else {
                return mid;
            }
        }
        return -1;
    }

    public static void main(String[] args) {
        int[] sorted = {2, 5, 9, 13, 21, 34};

        System.out.println("Linear 21: " + linearSearch(sorted, 21));
        System.out.println("Binary 21: " + binarySearch(sorted, 21));
        System.out.println("Binary 8: " + binarySearch(sorted, 8));
        System.out.println("Empty: " + binarySearch(new int[0], 2));

        long pairs = (long) 100_000 * 99_999 / 2;
        System.out.println("Pairs: " + pairs);
    }
}
```

Save as `SearchQuality.java`, then run:

```bash
javac SearchQuality.java
java SearchQuality
```

Standard output:

```text
Linear 21: 4
Binary 21: 4
Binary 8: -1
Empty: -1
Pairs: 4999950000
```

The `Pairs` line illustrates another limit: the number of distinct pairs among 100,000 elements exceeds the maximum value of `int`. Casting `(long)` **before multiplication** ensures the arithmetic runs in `long`. Computing the pair count by formula is `O(1)`; actually iterating over every pair still takes `O(n²)` steps.

### Why Is the Binary Search Above Correct?

Consider the **half-open** index interval `[left, right)`: inclusive of `left`, exclusive of `right`. The invariant is: **if `target` exists in the array and has not yet been found, then at least one position containing it remains within the current interval**.

- **Initially:** `[0, a.length)` covers the whole array, so the invariant holds.
- **If `a[mid] < target`:** because the array is non-decreasing, every element from `left` to `mid` is strictly less than `target`. Eliminating them via `left = mid + 1` discards no valid answer.
- **If `a[mid] > target`:** every element from `mid` up to before `right` is strictly greater than `target`. Setting `right = mid` retains all positions that could still match.
- **If equal:** index `mid` is a valid result, so return it immediately.
- **When the interval is empty:** if no result has been returned yet, no position can contain `target`; returning `-1` is correct.

The length `right - left` is a non-negative integer. While the loop continues, `mid` always lies inside the interval and every non-returning branch **shrinks the interval by at least one element**; therefore, the program is guaranteed to terminate. The expression `left + (right - left) / 2` also avoids the `int` overflow risk of computing the midpoint as `(left + right) / 2`.

The proof above does **not** guarantee returning the first index when duplicates exist, and does **not** apply to unsorted arrays. For `a == null`, the program throws `NullPointerException`; the non-`null` condition is stated in the contract.

## 3. Efficiency: Analyzing Time and Memory

**Time complexity** describes how the number of basic operations grows as input size `n` increases, under a well-defined cost model. It is not directly a count of seconds. **Space complexity** describes how memory usage grows with input size; distinguish **auxiliary space** allocated additionally by the algorithm from the memory holding the input data itself.

Common notations:

| Notation | Meaning |
|---|---|
| `O(g(n))` | Asymptotic upper bound: growth rate does not exceed a constant multiple of `g(n)` for sufficiently large `n`. |
| `Ω(g(n))` | Asymptotic lower bound. |
| `Θ(g(n))` | Tight bound: both upper and lower bounds of the same order. |

For example, if the worst-case number of comparisons grows linearly with `n`, we can write `Θ(n)`; writing `O(n²)` is also true, though less specific. When saying "the algorithm has complexity `O(n)`," specify **whether time or space is meant** and **which case**.

| Search Algorithm | Data Condition | Best-Case Time | Worst-Case Time | Auxiliary Space |
|---|---|---|---|---|
| Linear | Unsorted allowed | `Θ(1)` if matched immediately | `Θ(n)` | `Θ(1)` |
| Binary | Sorted non-decreasing | `Θ(1)` if middle hits | `Θ(log n)` for `n ≥ 2` | `Θ(1)` (iterative) |

Why binary search is logarithmic: each iteration eliminates roughly half the candidates; after `k` steps, around `n / 2^k` positions remain, so roughly `log₂(n)` steps suffice until at most one position remains. The logarithm base does not change the `O` order.

Analysis must specify the scenario:

- **Best case:** most favorable input, e.g., the target is at the first position checked.
- **Worst case:** maximum steps across all valid inputs of the same size, useful for setting guarantees.
- **Average case:** meaningful only when an input distribution is stated; not automatically "halfway between best and worst."
- **Amortized:** evaluates average cost across **a sequence of operations** even when an occasional single operation is expensive; e.g., appending to a dynamic array typically has amortized `O(1)` cost even though resizing copies `O(n)` elements.

For the same problem, space analysis also has multiple scopes. Both search functions above use only a few integer variables, hence **auxiliary space `O(1)`**; counting the caller's input array, total storage still depends on `n`. A recursive binary search typically uses an extra `O(log n)` call stack.

## 4. Placing Complexity Within Resource Limits

Asymptotic notation helps rule out unscalable approaches, but algorithm selection must rely on the **real limits** of the problem and runtime environment.

### Processing Time

The table below only illustrates the **order of growth in operation count** when `n = 100,000`; this is not a millisecond prediction for any specific machine.

| Assumed Growth Rate | Approximate Operations at `n = 100,000` | Remark |
|---|---:|---|
| `log₂ n` | 17 | Usually very small |
| `n` | 100,000 | Usually manageable if each step is simple |
| `n log₂ n` | 1,700,000 | Usually reasonable for many in-memory problems |
| `n²` | 10,000,000,000 | Easily exceeds time limits |

These numbers cannot be turned into exact runtimes via a single universal constant: integer comparisons, disk I/O, object allocations, network queries, and string operations have vastly different costs. Constant factors, cache locality, data layout, and the JVM also matter greatly. For small inputs, an algorithm with a higher growth order can still run faster due to lower setup overhead.

### Memory and Call Stack

- An `int[]` of `n = 10,000,000` elements takes **about 40 MB just for element data** (4 bytes per `int`), plus object header, alignment, other data, and JVM overhead. This is a capacity estimate, not a guarantee of actual memory footprint.
- `int[]` stores primitive integers directly; `Integer[]` and many object collections incur reference, boxing, and memory-management overhead. Do not treat `O(n)` as proof that two structures use roughly the same bytes.
- Deep recursion consumes stack frames proportional to call depth, which can trigger `StackOverflowError` even when heap memory remains. For very deep problems, consider an iterative version or an explicitly managed data stack.
- Arrays, DP tables, graphs, and caches can scale with multiple parameters: e.g., an `n × m` table requires `Θ(nm)` cells. Account for data structure memory, not just variables in `main`.

### Numeric Limits and Out-of-Core Data

An algorithm can be logically right yet **fail on the chosen numeric type**. Counts, sums, products, indices, and sizes can overflow `int`; determine intermediate value bounds and use `long` or `BigInteger` when appropriate. Switching to `long` does not make unbounded calculations safe either.

When data exceeds RAM, disk read/write costs and seek counts can outweigh CPU operations. When data arrives over a network, also consider bandwidth, latency, output size, and streaming capability. Thus "correct and `O(n)`" is not enough to conclude an approach fits the resource budget.

## 5. Choosing a Solution Based on Total Cost

Suppose you must search for a value in an **unsorted array**:

- **Single lookup:** a linear `O(n)` scan is usually sensible. Sorting first then binary searching adds sorting cost, offering little benefit.
- **Many lookups on rarely changing data:** the cost of preparing a lookup structure can be amortized over many queries. You might sort and binary search, use a map/set when the problem permits, or pick another option based on memory and ordering needs.
- **Frequently changing data:** beyond lookup time, include the cost of insertions, deletions, updates, and maintaining sorted invariants or index structures.
- **Tight memory limits:** a faster auxiliary lookup structure may be infeasible; sometimes you trade more time for less memory.

Therefore, when comparing two options, look at the **total cost of the entire workflow**, including data preparation, call count, updates, memory, I/O, and exactness requirements. Never choose from a single isolated `O` notation.

### Process for Evaluating an Algorithm

1. **Write the contract:** valid inputs, exact outputs, edge cases, ordering/duplicate conditions.
2. **Prove correctness:** use invariants or induction; state clearly why no answer is missed and why the algorithm terminates.
3. **Count costs:** identify `n` (or `V`, `E`, `m`, etc.), loop/call counts, allocations, and auxiliary structures; distinguish best/worst/average cases when needed.
4. **Check against limits:** plug in maximum sizes to estimate operation counts and bytes, while checking overflow, recursion depth, and I/O.
5. **Test and benchmark:** compare against a simple reference solution on small inputs; test edge cases and purposefully large inputs; benchmark in a realistic environment when performance is critical.

Testing uncovers bugs but **does not replace a proof** for all inputs. When benchmarking on the JVM, avoid drawing conclusions from a single `System.nanoTime()` call: JIT compilation, warm-up, GC, and optimizations can skew measurements; for microbenchmarking, use dedicated tools such as JMH. Always separate data setup time from the measured operation's time when the benchmark goal calls for it.

## 6. Common Pitfalls and Self-Checks

| Pitfall | Consequence | Fix |
|---|---|---|
| Using binary search on an unsorted array | Can return `-1` even when the element exists | Check preconditions; if needed, sort and include its cost |
| Testing only a few "nice" examples | Misses bugs on empty, 1-element, duplicate, or boundary positions | Use an edge-case suite and compare against a reference algorithm |
| Stating `O(n)` without specifying the resource | Easily confuses time with space or worst case with average case | State input size variable, resource type, and case |
| Assuming `O(log n)` is always faster than `O(n)` | Ignores preprocessing, unsorted data, and constant overhead | Cost the entire pipeline and consider actual input sizes |
| Using `int` for large combinatorial counts | Overflow, negative or silently wrong results | Estimate max values, widen types before multiplication |
| Recursion failing to progress toward base case | Infinite loop or stack overflow | Prove each step reduces a finite quantity |
| Forgetting auxiliary structure memory | Heap exhaustion or GC pressure | Estimate bytes and measure actual memory usage |

For the search program above, a minimal test suite should include: empty array; single matching/non-matching element; target at first/last/middle index; absent value; arrays with negative numbers and duplicates. When randomized testing on **sorted arrays**, compare found/not-found outcomes of `binarySearch` against `linearSearch`; with duplicates, do not force both methods to return the same index—only require that the returned index actually holds the target value.

## 7. Self-Practice to Check Your Thinking

**Exercise 1.** With `n = 100,000`, roughly how many iterations does a loop inspecting every pair of distinct elements take? Should it be considered lightweight just because each comparison takes `O(1)`?

**Hint:** the number of unordered pairs is `n(n - 1)/2 = 4,999,950,000`; computing the count by formula takes constant steps, but **enumerating all pairs** still takes `Θ(n²)`.

**Exercise 2.** Why doesn't binary search need to try every position sequentially? State the invariant of `[left, right)`, the strictly decreasing quantity, and the input condition that validates the argument.

**Hint:** non-decreasing order lets us discard half of the interval after each comparison; the interval length shrinks down to 0.

**Exercise 3.** You need to find 1 value in an unsorted array and will never use the array again. Should you sort the entire array first to use binary search?

**Hint:** usually not; a linear scan costs `O(n)` with no preprocessing. The decision can flip when there are many queries or the data is already sorted.

**Exercise 4.** A graph traversal algorithm runs in `O(V + E)` time, where `V` is the number of vertices and `E` is the number of edges. Why is writing just `O(n)` without defining `n` misleading?

**Hint:** graph size has at least two independent parameters; a dense graph can have far more edges than vertices.

## Key Takeaways

**Correctness** answers "does the algorithm always return a valid answer and terminate for all valid inputs?". **Efficiency** answers "how do required steps and space grow as the problem scales?". **Resource limits** answer "given concrete sizes, time, RAM, numeric types, and environment, is this approach viable?". Always evaluate all three before choosing a solution.
