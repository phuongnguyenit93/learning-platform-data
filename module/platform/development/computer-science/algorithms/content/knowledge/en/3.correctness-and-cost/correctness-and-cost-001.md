# Loop Invariants and Step-by-Step Proof

## 1. Why Do We Need Loop Invariants?

A program may return the right result on a few test inputs yet still fail on other cases. To prove that **an algorithm is correct for all valid inputs**, we must explain why each processing step preserves the required conditions and why the program ultimately returns the required result.

A **loop invariant** is a statement about program state chosen so that it **holds at a consistent point in every iteration**, usually right before checking the loop condition. An invariant connects the initial state to the final state; it is not merely a remark about a few intermediate values.

For example, in a loop that accumulates the elements of an array, the statement "`sum` is nonnegative" is often false if the array contains negative numbers and is not strong enough to prove the final result. A more useful statement is: **`sum` equals the sum of the elements processed so far**. This describes the exact work completed at each step.

A complete loop proof consists of two distinct parts:

- **Partial correctness:** if the program terminates, its output satisfies the specification.
- **Termination:** for every valid input, the loop stops after a finite number of steps.

Combining both parts yields **total correctness**. Even an invariant that holds on every iteration does not by itself guarantee that the program will stop.

## 2. From Specification to Proof: P, I, B, Q

We commonly use the notation:

| Symbol | Role | Question to answer |
|---|---|---|
| `P` | Precondition | What must the input satisfy before execution? |
| `I` | Invariant | What property is maintained at the start of each iteration? |
| `B` | Loop guard | When does the loop body execute? |
| `Q` | Postcondition | What must the result satisfy upon termination? |
| `V` | Progress measure (variant/ranking function) | What nonnegative integer value strictly decreases on each iteration? |

Loop template:

```text
Initialize state
while (B) {
    Process and update state
}
Return result
```

Proof procedure:

1. **Initialization:** from `P` and the initialization state, deduce that `I` holds before the first evaluation of `B`.
2. **Maintenance:** assume `I` and `B` both hold at the start of an iteration. Prove that executing the loop body brings the program back to a state satisfying `I` before the next check.
3. **Deriving the result:** when the loop terminates normally, we know `I ∧ ¬B`; use these two facts to deduce `Q`.
4. **Termination proof:** find `V` that is bounded below (typically `V ≥ 0`) and strictly decreases after each continuing iteration. For a loop with finitely many states or other explicitly stated conditions, an equivalent termination argument may be used; simply saying "`i` is increasing" is insufficient without an upper bound.

Intuitively, the reasoning diagram is:

```text
P
  └─ init ──> I
              │
       I and B│ run loop body
              └─> I  (preserved for the next iteration)
              │
      I and ¬B└─> Q
Additionally: V is nonnegative and decreases each iteration to guarantee termination.
```

You must choose **one consistent checkpoint for the invariant**. For a `for (init; condition; update)` loop, if the start of an iteration is chosen as *before evaluating `condition`*, then the `update` operation must also be accounted for in the maintenance step. For `break` or `return` statements, you must prove separately that the exit branch satisfies the postcondition.

### What Does a "Sufficiently Strong" Invariant Mean?

For instance, `0 ≤ i ≤ n` is a good invariant for **index bounds**, but it cannot prove that the accumulated sum has the exact value. We usually need **multiple simultaneous clauses**, including both index constraints and the relationship between variables and the processed portion of the data.

There is no automatic formula for every problem. A practical tip is to look at the **desired result at the end** and replace "all data" with "the data traversed so far" to derive an invariant candidate.

## 3. Example 1 — Accumulation: Proof by Array Prefix

**Problem:** given a non-`null` integer array `a`, compute the sum of all elements. The array may be empty, contain negative numbers, or contain duplicate values.

Use the notation `Σ a[0..i)` for the sum of elements at indices `0, 1, …, i-1`; the empty prefix has sum 0.

```java
static long sumArray(int[] a) {
    long sum = 0;
    for (int i = 0; i < a.length; i++) {
        sum += a[i];
    }
    return sum;
}
```

**Specification:**

- `P`: `a != null`.
- `Q`: result equals `Σ a[0..n)` where `n = a.length`.
- `I` (right before checking `i < n`): `0 ≤ i ≤ n` **and** `sum = Σ a[0..i)`.

**Step 1 — Initialization.** Before the first iteration, `i = 0` and `sum = 0`. The prefix `[0,0)` is empty, so its sum is 0. Both parts of `I` hold.

**Step 2 — Maintenance.** Assume at the start of an iteration we have `0 ≤ i < n` and `sum = Σ a[0..i)`. The statement `sum += a[i]` adds the exact next element, yielding `Σ a[0..i+1)`. Then the `for` loop executes `i++`; thus at the start of the next check, `sum = Σ a[0..i)` with the new index. No element is skipped or added twice.

**Step 3 — Upon Exit.** The condition `i < n` is false. Since the invariant still guarantees `i ≤ n`, it follows that `i = n`. Substituting into the prefix sum formula gives `sum = Σ a[0..n)`, matching `Q`.

**Step 4 — Termination.** Let `V = n - i`. While looping continues, `V > 0`; after each iteration, `i` increases by 1 so `V` decreases by 1. Because `V` is a nonnegative integer at the checkpoints, the loop must stop.

### Tracing Each Check

For `a = [4, -2, 7]`, the following table records the state **right before checking `i < 3`**:

| Check | `i` | `sum` | Processed elements | `V = 3 - i` |
|---|---:|---:|---|---:|
| Initial | 0 | 0 | Empty prefix | 3 |
| After iteration 1 | 1 | 4 | `[4]` | 2 |
| After iteration 2 | 2 | 2 | `[4, -2]` | 1 |
| After iteration 3 | 3 | 9 | `[4, -2, 7]` | 0 |

In the last row, the loop condition is false and `sum = 9` is the exact sum. The table only helps **visualize** the invariant; the initialization–maintenance–termination argument is the actual proof for *all* valid arrays.

**Cost:** `n` additions, `Θ(n)` time and `Θ(1)` auxiliary space. Using `long` avoids `int` overflow when the sum of `int` values is large; since Java array lengths are represented by `int`, the sum of `int` values still fits within the `long` range. If a problem has data outside this range or other intermediate calculations, overflow risk must be re-analyzed.

## 4. Example 2 — Finding the First Occurrence

**Problem:** given a non-`null` array `a`, return the **smallest** index `i` such that `a[i] == target`; if none exists, return `-1`. The array is not required to be sorted.

```java
static int firstIndexOf(int[] a, int target) {
    int i = 0;
    while (i < a.length && a[i] != target) {
        i++;
    }
    return i == a.length ? -1 : i;
}
```

**Invariant at the start of an iteration:** `0 ≤ i ≤ n` and **every element at positions `j < i` differs from `target`**. Symbolically, `∀j, 0 ≤ j < i : a[j] != target`.

- **Initialization:** `i = 0`, no position precedes `i`; the statement "every element before `i` differs from `target`" holds vacuously on the empty set.
- **Maintenance:** an iteration runs only when `i < n` and `a[i] != target`. Thus after `i++`, the entire new prefix `[0,i)` still does not contain `target`.
- **Exit because `i == n`:** the entire array has been ruled out, so `-1` is correct.
- **Exit because `a[i] == target`:** index `i` actually holds `target`; the invariant guarantees that no smaller index contains it, so this is the **first occurrence**.
- **Termination:** `V = n - i` decreases by 1 on each iteration. Accessing `a[i]` is safe because `&&` evaluates from left to right and short-circuits when `i < n` is false.

For example, `[5, 8, 5, 2]` with `target = 5` returns `0`, not `2`. If we only used the invariant "every traversed element is an integer," the statement might be true but is **not strong enough** to deduce that the result is the *first* occurrence.

**Cost:** best case `Θ(1)`; worst case `Θ(n)`; auxiliary space `Θ(1)`.

## 5. Example 3 — Finding the First Insertion Position with a Half-Open Interval

This problem requires a tighter invariant because we eliminate **multiple positions in a single iteration**.

**Problem:** given a **nondecreasingly sorted** array `a` and a key `key`, return the smallest index `p` such that `a[p] ≥ key`. If all elements are less than `key`, return `a.length`. This operation is commonly called `lowerBound`. When multiple elements equal `key`, the result is their first index.

```java
static int lowerBound(int[] a, int key) {
    int left = 0;
    int right = a.length;

    while (left < right) {
        int mid = left + (right - left) / 2;
        if (a[mid] < key) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }
    return left;
}
```

**Model choice:** the candidate interval is `[left, right)`, **inclusive of `left` and exclusive of `right`**. Let `n = a.length`.

**Invariant at the start of each iteration** has three parts:

1. `0 ≤ left ≤ right ≤ n`.
2. For all `j < left`: `a[j] < key`.
3. For all `j ≥ right` and `j < n`: `a[j] ≥ key`.

Reading: the entire left region has been proven **too small**, the entire right region has been proven **large enough**; only the middle interval still needs to be examined for the boundary position.

**Initialization.** `left = 0`, `right = n`. Both excluded regions are empty, so the clauses about them hold; the indices satisfy `0 ≤ 0 ≤ n ≤ n`.

**Maintenance, `a[mid] < key` branch.** Because the array is nondecreasing, every element at position `j ≤ mid` is also less than `key`. We can discard both `mid` and everything to its left by setting `left = mid + 1`. The previously proven right region remains unchanged.

**Maintenance, `a[mid] ≥ key` branch.** Because the array is nondecreasing, every position `j ≥ mid` has an element `≥ key`. We set `right = mid`, keeping `mid` as a candidate that could be the first position; the previously proven left region remains unchanged.

**Termination.** When `left < right` is false, the index bounds part of the invariant gives `left == right == p`. All positions before `p` have values less than `key`; all positions from `p` to the end of the array have values `≥ key`. Thus `p` is the smallest boundary sought. For an empty array, `left = right = 0` from the start, so returning 0 is correct.

**Termination proof.** Choose `V = right - left`. On each iteration, `V > 0` and `left ≤ mid < right`. The first branch increases `left` by at least one; the other branch decreases `right` by at least one. Therefore `V` always strictly decreases and stays nonnegative. Computing `mid = left + (right - left) / 2` also avoids `left + right` addition that could overflow `int`.

### Trace with Duplicate Elements

For `a = [1, 3, 3, 8, 10]` and `key = 3`:

| State before iteration | `mid` | `a[mid]` | Proof for narrowing | State after iteration |
|---|---:|---:|---|---|
| `[0, 5)` | 2 | 3 | `a[2] ≥ 3`; first position is not after 2 | `[0, 2)` |
| `[0, 2)` | 1 | 3 | `a[1] ≥ 3`; retain index 1 | `[0, 1)` |
| `[0, 1)` | 0 | 1 | `a[0] < 3`; eliminate index 0 | `[1, 1)` |

Upon exit, `left = right = 1`. The answer is 1 even though `a[2]` is also 3. For `key = 5`, the result is 3 (the index of value 8); for `key = 11`, the result is 5 (the insertion position after the last element).

**Cost:** each iteration halves the candidate interval approximately, so worst-case time is `Θ(log(n + 1))` and auxiliary space is `Θ(1)`. This is an important distinction: the correctness proof relies on *index partitioning and array ordering*, whereas the complexity proof relies on *interval shrinkage rate*.

**Do not drop the precondition:** if the array is unsorted, the reasoning "every element to the left is also smaller" or "every element to the right is also larger" is invalid. In that case the code may still terminate, but the result is not guaranteed to be correct.

## 6. Example 4 — Nested Loops in Insertion Sort

A multi-loop algorithm proof should be separated into an **outer loop invariant** and an **inner loop invariant**.

`insertion sort` takes each element at position `i`, holds it in `key`, shifts larger elements to the right, and then places `key` in the appropriate position.

```java
static void insertionSort(int[] a) {
    for (int i = 1; i < a.length; i++) {
        int key = a[i];
        int j = i - 1;

        while (j >= 0 && a[j] > key) {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = key;
    }
}
```

**Outer loop invariant:** before the iteration with index `i`, the prefix `a[0..i)` is **sorted in nondecreasing order** and contains the exact **multiset** of original values of that prefix—meaning no values are lost or fabricated after each outer iteration completes.

- **Initialization:** before `i = 1`, the single-element prefix is trivially sorted.
- **Maintenance:** take `key = a[i]`. Since `a[0..i)` is sorted, we shift elements larger than `key` to the right, then insert `key` into the resulting "gap." The prefix `a[0..i+1)` becomes ordered and contains the exact values of the old prefix plus `key`.
- **Termination:** when `i = n`, all of `a[0..n)` is sorted; together with multiset preservation, it is a sorted permutation of the input.

**Inner loop invariant:** at the start of each inner iteration, `key` is still preserved in its own variable; the elements already shifted into the range from `j+2` to `i` are all **greater than `key`**, in the exact relative order of the original segment. Position `j+1` is where `key` will be placed if no more elements need to be shifted. When `j < 0` or `a[j] ≤ key`, placing `key` into `a[j+1]` makes the prefix ordered. During shifting, the array may temporarily hold a duplicate copy of a value; therefore we only assert multiset preservation **after reinserting `key`**, rather than mechanically applying the outer loop invariant in the middle of the inner loop body.

The termination variant of the inner loop is `j + 1`: while the loop runs it is positive and decreases by 1 each iteration. The outer loop has variant `n - i`. Because the condition `a[j] > key` is used, elements equal to `key` do not pass each other; the algorithm preserves the relative order of equal values (**stable**).

With input `[5, 2, 4, 1]`, after each outer iteration we obtain:

| Outer iteration | Sorted prefix | Array after insertion |
|---|---|---|
| `i = 1` | `[2, 5]` | `[2, 5, 4, 1]` |
| `i = 2` | `[2, 4, 5]` | `[2, 4, 5, 1]` |
| `i = 3` | `[1, 2, 4, 5]` | `[1, 2, 4, 5]` |

Worst-case time complexity is `Θ(n²)` since up to nearly `i` elements may be shifted at iteration `i`; best case is `Θ(n)` when the array is already sorted. Auxiliary space is `Θ(1)`.

## 7. Compilable and Runnable Java 17+ Program

All examples are combined into a standalone program to test with real data and compare the outputs against the proofs presented above.

Save the following code to `LoopInvariantDemo.java`:

```java
import java.util.Arrays;

public final class LoopInvariantDemo {
    static long sumArray(int[] a) {
        long sum = 0;
        for (int i = 0; i < a.length; i++) {
            sum += a[i];
        }
        return sum;
    }

    static int firstIndexOf(int[] a, int target) {
        int i = 0;
        while (i < a.length && a[i] != target) {
            i++;
        }
        return i == a.length ? -1 : i;
    }

    // Preconditions: a != null; a sorted in nondecreasing order.
    static int lowerBound(int[] a, int key) {
        int left = 0;
        int right = a.length;
        while (left < right) {
            int mid = left + (right - left) / 2;
            if (a[mid] < key) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }
        return left;
    }

    static void insertionSort(int[] a) {
        for (int i = 1; i < a.length; i++) {
            int key = a[i];
            int j = i - 1;
            while (j >= 0 && a[j] > key) {
                a[j + 1] = a[j];
                j--;
            }
            a[j + 1] = key;
        }
    }

    public static void main(String[] args) {
        System.out.println("Sum: " + sumArray(new int[]{4, -2, 7}));
        System.out.println("First 5: " + firstIndexOf(new int[]{5, 8, 5, 2}, 5));
        System.out.println("Missing 7: " + firstIndexOf(new int[]{5, 8, 5, 2}, 7));

        int[] sorted = {1, 3, 3, 8, 10};
        System.out.println("Bound 3: " + lowerBound(sorted, 3));
        System.out.println("Bound 5: " + lowerBound(sorted, 5));
        System.out.println("Bound 11: " + lowerBound(sorted, 11));
        System.out.println("Empty bound: " + lowerBound(new int[0], 2));

        int[] toSort = {5, 2, 4, 1};
        insertionSort(toSort);
        System.out.println("Sorted: " + Arrays.toString(toSort));
    }
}
```

In a terminal in the directory containing the file:

```bash
javac LoopInvariantDemo.java
java LoopInvariantDemo
```

Output:

```text
Sum: 9
First 5: 0
Missing 7: -1
Bound 3: 1
Bound 5: 3
Bound 11: 5
Empty bound: 0
Sorted: [1, 2, 4, 5]
```

The code assumes passed arrays are non-`null`. In addition, `lowerBound` assumes the array is sorted in nondecreasing order. If the contract changes (for instance requiring a clear error when receiving `null`), input handling and the corresponding proof must be added.

## 8. Common Proof and Implementation Mistakes

| Mistake | Why it is dangerous | How to check or fix |
|---|---|---|
| Choosing too weak an invariant, like "`i ≥ 0`" | Upon exit, you still cannot deduce the right output | Relate the invariant to the processed data and `Q` |
| Choosing a condition true only at the end, not at the start | Cannot prove the initialization step | Immediately test the state before the first iteration, including an empty array |
| Examining only the loop body while forgetting the `for` update | Invariant may fail at the next check | Simulate the full cycle: check → body → update → check |
| Confusing `[left,right]` with `[left,right)` | Off-by-one error or out-of-bounds access | Explicitly record which bound is inclusive and which is exclusive; test n = 0, 1 |
| Changing `left = mid + 1` to `left = mid` | When `mid == left`, the interval does not shrink; loop may run forever | Identify `V` and prove it decreases on **every** branch |
| Using `right = mid - 1` in `lowerBound` | May discard position `mid` even when it is the first answer | The `a[mid] ≥ key` branch must retain `mid`: `right = mid` |
| Ignoring duplicate elements or negative numbers | Output works on sample data but fails on other valid inputs | Clarify the contract and check boundary cases |
| Proving correctness without proving termination | Algorithm may loop infinitely | Construct a strictly decreasing nonnegative quantity |
| Treating tests on a few inputs as a proof | Does not cover infinitely many or vast numbers of possible inputs | Test to find bugs; reason mathematically to prove generality |
| Using the outer loop invariant while the inner loop is shifting elements | Array may temporarily contain duplicated values | Distinguish the checkpoints of the two loops; store `key` separately |

**Important counterexample:** if in binary search we write `left = mid` when `a[mid] < key`, with `a = [1]` and `key = 2`, the state `left = 0, right = 1` gives `mid = 0` on every iteration; `left` never changes, so the loop never terminates. This example refutes the claim "each iteration definitely narrows the interval" even if a few other runs appear to work.

A useful way to find bugs is **table tracing**: record the state before checking the condition, determine which branch executes, record the state after updating, and then verify the invariant and progress measure again. If any branch fails to decrease `V` or fails to preserve `I`, either the code or the reasoning must be fixed before claiming correctness.

## 9. Practice Proving on Your Own

**Exercise 1 — Counting positive elements.** Write a function returning the number of elements `> 0` in an array. Choose an invariant relating `count` to the number of positive elements in the prefix `[0,i)`, prove initialization–maintenance–termination, and state the complexity.

*Hint:* when visiting position `i`, increment `count` only if `a[i] > 0`. Use `V = n - i`.

**Exercise 2 — Fixing a broken loop.** Someone uses `left = mid` in the `a[mid] < key` branch of `lowerBound`. Find an input that causes the loop not to stop and fix a single statement.

*Reference answer:* `a = [1], key = 2`; replace with `left = mid + 1`.

**Exercise 3 — Proving minimum element.** For a nonempty array, design a loop maintaining `min` as the smallest value in the examined prefix. Write `P`, `I`, `Q`, and `V`; explain why the "nonempty array" condition is necessary if initializing `min = a[0]`.

*Hint:* start iterating from `i = 1`; at the start of an iteration, `min` is the smallest value in `a[0..i)`. Terminate when `i = n`.

**Exercise 4 — Nested loop invariant.** Explain why the statement "the entire array is always sorted" is **not** a valid invariant of insertion sort. State which prefix is sorted at the start of the outer loop and why `key` must be saved before shifting elements.

*Hint:* at the start of outer iteration `i`, only the prefix `[0,i)` is guaranteed sorted. During shifting, keeping `key` ensures the value to be inserted is not lost.

**Exercise 5 — Comparing proof and cost.** Both `sumArray` and `lowerBound` have an invariant and a progress measure. Why does one function take `Θ(n)` steps in the worst case, while the other takes only `Θ(log(n+1))`?

*Hint:* `sumArray` processes exactly one additional element per iteration; `lowerBound` eliminates roughly half the candidates per iteration thanks to the sortedness condition.

## Key Takeaways

- **Specify the problem accurately first:** clearly state the input condition `P` and output condition `Q`.
- **Choose a sufficiently strong invariant:** describe what has been proven true about the processed data while keeping indices within valid bounds.
- **Prove at three points:** the invariant holds at initialization, is preserved after each iteration, and combines with the exit condition to imply the result.
- **Prove loop termination separately:** find a quantity bounded below that strictly decreases on every continuing branch.
- **Use tracing and testing to verify your reasoning:** especially with empty, single-element, duplicate, and index-boundary inputs. They help uncover counterexamples, though they do not replace a general proof.

When you can carry out these steps, you can explain **why each state update is valid**, rather than merely saying "the program produced the right output."
