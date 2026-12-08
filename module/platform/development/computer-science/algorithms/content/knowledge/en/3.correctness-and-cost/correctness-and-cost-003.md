# Proving Termination with Decreasing Measures

A **termination proof** answers the question: for every input satisfying the preconditions, does the algorithm stop after a finite number of steps? A foundational technique is finding a **decreasing measure** (also called a *ranking function* or *loop variant*): a number or tuple of values representing the remaining work, always residing in an ordered set that cannot decrease forever, and **strictly decreasing whenever the algorithm continues**.

Within **correctness and cost**, three tasks must be distinguished: proving the algorithm **terminates**, proving **when it terminates the result is correct**, and analyzing **how much time/memory it consumes**. They are related but do not replace one another. A loop that stops immediately can still return the wrong answer; a loop that answers correctly if it stops can still run forever.

## 1. Intuition: You Cannot Count Down Forever in the Natural Numbers

Consider this illustrative Java snippet:

```java
int remaining = 5;
while (remaining > 0) {
    remaining--;
}
```

The values of `remaining` across condition checks are `5, 4, 3, 2, 1, 0`. We know the loop stops for three reasons:

1. While the loop keeps running, `remaining` is a positive integer.
2. Each iteration, `remaining` decreases by exactly one unit.
3. This value cannot decrease infinitely while remaining a nonnegative integer.

The key point is **not** seeing a variable named `remaining` or a `--` operator. You must prove the measure decreases **along every execution branch**, has a **lower bound**, and belongs to a domain with **no infinite strictly descending chains**.

For instance, `while (x != 0) { x -= 2; }` starting with `int x = 5` never terminates: the values remain odd (even after Java integer wrap-around overflow), so they never reach 0. Although "subtract 2" looks like it is decreasing, we lack a nonnegative integer measure that always decreases across continuing states.

## 2. Precise Formulation: Ranking Function

Let `s` be the state at the start of a loop iteration, `G(s)` the continuation condition, and `s'` the state after the loop body finishes. We need to choose a function `V(s)` as the **decreasing measure**. The easiest case to use is `V(s)` taking values in the nonnegative integers `N = {0, 1, 2, ...}`.

To prove termination, the following conditions must hold for every state reachable under the preconditions:

- **Well-definedness and lower bound:** `V(s) >= 0` at the corresponding checkpoints. If the expression uses arithmetic operations in the program, overflow and domain conditions of the expression must also be examined.
- **Strict decrease:** Whenever `G(s)` is true and the loop body completes without returning from the function immediately, `V(s') < V(s)`. For integers, this means decreasing by at least 1, not merely non-increasing.
- **Finite work per step:** One iteration of the loop body executes finitely many operations. If the body contains another loop, recursion, or a subcall at risk of non-termination, that part must be proven separately.
- **Sufficiently strong preconditions:** The arguments above must hold for all valid inputs. For instance, you cannot assume `n >= 0` if the function accepts negative `n` without handling it.

**Proof by contradiction:** Suppose an infinite execution path exists. Since each iteration strictly decreases the measure, we obtain `V(s₀) > V(s₁) > V(s₂) > ... >= 0`. There is no infinite strictly decreasing sequence of nonnegative integers. Thus the assumption of an infinite run is false, so the loop terminates.

A loop may **return early** when a result is found. A `return` branch already exits the function; only branches that **continue to the next iteration** require proving that the measure decreases. A `throw` branch also terminates the execution path under consideration, though whether it meets the function specification is a separate correctness question.

### How to Write a Complete Proof

A clear proof should state:

1. **Preconditions**: e.g., `n >= 0`, array is sorted, divisor is nonzero.
2. **Choice of measure**: `V = ...`; describe what remaining work it represents.
3. **Proof of nonnegativity**: why `V >= 0` holds before and after valid iterations.
4. **Proof of strict decrease**: check every control-flow branch after which the loop can continue.
5. **Conclusion**: the value domain of V has no infinite descending sequence, so the loop must stop.
6. **Only then prove result correctness and cost**: use invariants/postconditions to verify correctness; count iterations and cost per iteration to evaluate performance.

**Note:** If V is a nonnegative integer that decreases by at least 1 each iteration, then the number of iterations can be bounded by the initial value of V (when the above conditions hold at each check). That is a **bound on iteration count**, not necessarily a time bound O(initial V) if the cost per loop body varies. In particular, a valid bound may be looser than the actual complexity.

## 3. Basic Example: Sum from 1 to n

Problem: for `n >= 0`, compute `1 + 2 + ... + n`.

```java
static long sumToN(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }

    long sum = 0;
    int remaining = n;
    while (remaining > 0) {
        sum += remaining;
        remaining--;
    }
    return sum;
}
```

This is an **illustrative method snippet**, not a standalone file; the complete program is in Section 7.

**Termination proof:**

- Precondition after checking `n`: `n >= 0`.
- Choose `V = remaining`. Initially `V = n >= 0`.
- Each iteration runs only if `remaining > 0`. Afterward `remaining` decreases by one and stays nonnegative.
- Because `V_new = V_old - 1 < V_old`, the loop stops after n iterations; if `n = 0`, the loop does not run.

**Correctness proof:** Before each iteration, `sum` is the sum of traversed values from n down to `remaining + 1`. After adding and decrementing `remaining`, this property still holds. When `remaining = 0`, all numbers 1..n have been added, so the function returns `n(n + 1)/2`.

**Cost:** Each iteration is O(1), n iterations, total time O(n), auxiliary space O(1). The maximum result value for nonnegative `int` n still fits within the `long` range.

## 4. Key Example: Binary Search Using an Expression Measure

Binary search maintains a position interval `[left, right]` on an **ascending sorted** array:

```java
static int binarySearch(int[] sorted, int target) {
    int left = 0;
    int right = sorted.length - 1;

    while (left <= right) {
        int mid = left + (right - left) / 2;
        if (sorted[mid] == target) {
            return mid;
        }
        if (sorted[mid] < target) {
            left = mid + 1;
        } else {
            right = mid - 1;
        }
    }
    return -1;
}
```

Choose **measure `V = right - left + 1`** — the number of elements that could still contain `target`. We do not need an explicit `remaining` counter variable in the program.

- **Start:** `left = 0`, `right = sorted.length - 1`; hence `V = sorted.length >= 0`, even for an empty array.
- **Before an iteration:** The condition `left <= right` implies `V >= 1`.
- **Found:** `return mid` terminates the function immediately.
- **Middle value less than target:** `left` becomes `mid + 1`. Because `mid >= left_old`, the left bound increases by at least 1; V strictly decreases.
- **Middle value greater than target:** `right` becomes `mid - 1`. Because `mid <= right_old`, the right bound decreases by at least 1; V strictly decreases.
- **When no candidates remain:** `left = right + 1`, V equals 0, the condition fails, and the function returns -1.

Every continuing branch decreases V. V is nonnegative, so the loop terminates.

**Correctness invariant:** If `target` still exists and has not been found yet, there must be a position holding it within `[left, right]`. Because the array is sorted, discarding half the interval based on comparing with `sorted[mid]` is safe. When the interval is empty, returning -1 is right. **Termination proof does not automatically prove this:** if the array is unsorted, the interval still shrinks and the algorithm still stops, yet it may return the wrong answer.

**Time bound:** Decreasing by at least 1 is enough to prove termination and gives a loose iteration bound. Each iteration actually eliminates roughly half the candidates, so the iteration count is O(log n) for n > 0; auxiliary space of the iterative version is O(1). The `mid` formula avoids overflow in `left + right`.

## 5. Example of Uneven Decrease: Euclid's Algorithm

Euclid's algorithm computes the GCD of two nonnegative integers, not both zero:

```java
static int gcd(int a, int b) {
    if (a < 0 || b < 0 || (a == 0 && b == 0)) {
        throw new IllegalArgumentException(
                "a, b must be nonnegative and not both zero");
    }
    while (b != 0) {
        int remainder = a % b;
        a = b;
        b = remainder;
    }
    return a;
}
```

Choose **V = b**. Upon entering the loop body, `b > 0`. With `a >= 0` and `b > 0`, integer remainder satisfies `0 <= a % b < b`. After the updates, `b_new = a_old % b_old`; thus `0 <= V_new < V_old`. The algorithm stops because b cannot strictly decrease forever in the nonnegative integers.

For `gcd(48, 18)`, the sequence of measure values is `18 → 12 → 6 → 0`. The loop condition no longer holds at 0.

**Result correctness proof:** The mathematical identity `gcd(a, b) = gcd(b, a mod b)` for b > 0 guarantees the GCD is preserved across each iteration. When b = 0, the result is a. For `gcd(0, 7)`, one iteration produces the pair (7, 0), so it returns 7. The pair (0, 0) is excluded by the specification.

**Cost:** Decreasing b shows termination, but the actual number of steps is bounded more tightly by O(log max(a, b)) in a model where arithmetic operations on fixed-word-length integers have constant cost.

## 6. Recursion: Every Subcall Must Advance Toward the Base Case

For recursion, the decreasing measure can be the size of the subproblem parameter. Consider computing `n!` for `n >= 0`:

```java
static java.math.BigInteger factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    if (n == 0) {
        return java.math.BigInteger.ONE;
    }
    return java.math.BigInteger.valueOf(n).multiply(factorial(n - 1));
}
```

Choose **V(n) = n**. For `n = 0`, the function stops immediately. For `n > 0`, there is only the call `factorial(n - 1)` and `0 <= n - 1 < n`. Because each subcall decreases the measure within the nonnegative integers, the recursive call chain is finite.

For a function with multiple recursive calls, you must prove that **each subcall** decreases the corresponding measure. A call tree may contain many branches, yet if each node spawns finitely many subcalls and the depth is bounded by a decreasing measure, the entire tree remains finite.

**Distinguishing mathematical proof from JVM limits:** Algorithmically the recursive function has finite depth; for sufficiently large n, Java may throw `StackOverflowError` before returning normally due to stack limits. `BigInteger` avoids numeric overflow of the factorial result, but does not eliminate stack, RAM, or time limits. When very large n must be handled, an iterative version may be more appropriate.

## 7. Complete Java 17+ Program

Save the file as **`TerminationWithVariant.java`**. The examples include countdown, Euclid's algorithm, binary search, and recursion. It can be compiled and run on JDK 17 or later.

```java
import java.math.BigInteger;

public class TerminationWithVariant {
    static long sumToN(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }
        long sum = 0;
        int remaining = n;
        while (remaining > 0) {
            sum += remaining;
            remaining--;
        }
        return sum;
    }

    static int gcd(int a, int b) {
        if (a < 0 || b < 0 || (a == 0 && b == 0)) {
            throw new IllegalArgumentException(
                    "a, b must be nonnegative and not both zero");
        }
        while (b != 0) {
            int remainder = a % b;
            a = b;
            b = remainder;
        }
        return a;
    }

    static int binarySearch(int[] sorted, int target) {
        int left = 0;
        int right = sorted.length - 1;
        while (left <= right) {
            int mid = left + (right - left) / 2;
            if (sorted[mid] == target) {
                return mid;
            }
            if (sorted[mid] < target) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        return -1;
    }

    static BigInteger factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }
        if (n == 0) {
            return BigInteger.ONE;
        }
        return BigInteger.valueOf(n).multiply(factorial(n - 1));
    }

    public static void main(String[] args) {
        int[] sorted = {2, 4, 6, 8, 10};

        System.out.println("sumToN(5) = " + sumToN(5));
        System.out.println("sumToN(0) = " + sumToN(0));
        System.out.println("gcd(48, 18) = " + gcd(48, 18));
        System.out.println("gcd(0, 7) = " + gcd(0, 7));
        System.out.println("binarySearch(8) = " + binarySearch(sorted, 8));
        System.out.println("binarySearch(7) = " + binarySearch(sorted, 7));
        System.out.println("binarySearch(empty, 1) = "
                + binarySearch(new int[0], 1));
        System.out.println("factorial(5) = " + factorial(5));
    }
}
```

Run commands:

```bash
javac TerminationWithVariant.java
java TerminationWithVariant
```

Stdout:

```text
sumToN(5) = 15
sumToN(0) = 0
gcd(48, 18) = 6
gcd(0, 7) = 7
binarySearch(8) = 3
binarySearch(7) = -1
binarySearch(empty, 1) = -1
factorial(5) = 120
```

Explanation: The sum from 1 to 5 is 15; the GCD of 48 and 18 is 6; the ascending array has value 8 at index 3 (0-based), while 7 is absent; an empty array also lacks the target; 5! is 120.

## 8. Nested Loops and Multi-Component Measures

A single variable need not decrease in **every operation** across a complex program. In such cases, we can prove each loop separately or use a tuple-valued measure.

Example:

```java
for (int i = 0; i < n; i++) {
    for (int j = i + 1; j < n; j++) {
        // Finite steps processing pair (i, j)
    }
}
```

Assume `n >= 0`. For a **fixed i**, the inner loop measure is `n - j`, which is nonnegative and decreases by 1 each time j increments. The inner loop terminates. For the outer loop, the measure is `n - i`; after each outer iteration finishes, i increments by 1, so the measure decreases. Thus the outer loop has finitely many iterations and each iteration takes finitely many steps, so the program terminates.

Reinitializing j on the next outer iteration causes no contradiction: a two-level independent proof is already sufficient. If a global order model is desired, use **lexicographic order** on nonnegative integer pairs such as `(n - i, n - j)` at appropriate control points: the first component decreases when i increases; when the first component is unchanged, the second component decreases when j increases. Lexicographic order on `N × N` likewise has no infinite strictly descending sequence.

Other cases may require a **multi-phase measure**, such as the pair `(remaining phases, remaining steps in current phase)`. One component may reset upward when switching phases while the preceding component decreases. You must prove that the ordering on the entire tuple is genuinely *well-founded* and that every continuing step decreases the tuple under that order.

**Cost differs from termination:** For the index-pair loop above, the total number of inner body executions is `n(n - 1)/2`, or O(n²) if each pair operation is O(1). Proving "each inner loop stops and the outer loop stops" only establishes finiteness; to obtain O(n²), you must count execution counts.

## 9. Counterexamples and Common Reasoning Errors

| Statement / Code snippet | Why it is insufficient or wrong | How to fix |
| --- | --- | --- |
| "A variable changes on every iteration" | It might oscillate between two values or change without approaching the exit condition | Find a measure with a strictly decreasing order |
| "The value is non-increasing" | `V_new = V_old` could happen forever | Prove `V_new < V_old` whenever the loop can continue |
| `while (x > 0) { if (x % 2 == 0) x--; }` | For positive odd x, there is no progress | Handle all branches or change the algorithm |
| `while (x != 0) { x -= 2; }`, starting with x = 5 | Value remains odd and can never equal 0, even under Java `int` wrap-around | To count down from nonnegative x: `while (x > 0) x = Math.max(0, x - 2);` |
| "V decreases and has a lower bound so it must stop" when V is a real number | The mathematical sequence `1, 1/2, 1/4, ...` is positive and decreases forever without reaching 0 | Use a well-founded value set or prove an appropriate positive minimum step decrease |
| "Proven that branch A decreases V" | Branch B might increase or leave V unchanged | Check **every** continuing branch |
| "Input size is finite" | A program can still loop infinitely on a finite input | Prove progress and exit condition |
| "Having a decreasing function means the result is right" | Only shows the algorithm stops, not that it returns the specified value | Loop invariants and postconditions are also needed |

**Caution on real numbers and floating-point numbers:** Mathematically, repeatedly halving a positive real number never reaches 0, so "positive and decreasing" is not enough. With Java `double`, halving can round/underflow to 0, yet special values like NaN, infinity, or operations making no intended progress can also appear. Proofs over ideal real numbers cannot be applied verbatim to floating-point numbers; actual semantics must be checked.

**Integer overflow:** When the measure expression is computed in `int`, arithmetic can overflow and break nonnegativity or decrease. For example, `x -= 2` for negative odd x will repeatedly wrap around; re-representing a value does not make it a valid ranking function. If defined over natural numbers in the proof, explain why the math and Java arithmetic match across all valid states.

## 10. Total Correctness, Termination, and Cost Analysis

The following table separates the three kinds of reasoning:

| Question | Primary tool | Conclusion |
| --- | --- | --- |
| If the function stops, is the result right? | Preconditions, invariants, postconditions, mathematical proof | Partial correctness |
| Does it definitely stop for all valid inputs? | Decreasing measure, lower bound, well-founded order, base cases | Termination |
| How much total work does it cost? | Iteration/call counts, cost per step, memory and preprocessing | Time and space complexity |

**Total correctness** requires both partial correctness and termination on the same valid input domain. A decreasing measure is a useful tool for proving termination, yet it does not replace invariant proofs or cost analysis.

In real implementations, RAM/stack limits, actual runtime, I/O operations, or waiting on external resources must also be considered. A theoretical proof of a loop does not by itself guarantee an external system will respond in finite time if there are unbounded blocking waits.

## 11. Exercises with Answers

**Exercise 1.** For binary search, why is `V = left` unsuitable, whereas `V = right - left + 1` works?

**Answer:** `left` may increase or stay unchanged, so it is not a decreasing measure. The remaining segment length is always nonnegative and decreases in every branch that does not return a result.

**Exercise 2.** A loop has a nonnegative integer measure V that decreases by at least 1 each iteration, with initial V equal to n. Can we immediately deduce O(n) time?

**Answer:** Under the stated assumptions, we only deduce that the number of iterations is at most n. If each iteration body takes O(n), total time can be O(n²). To prove a time bound, cost per iteration must be analyzed.

**Exercise 3.** Consider `int x = 7; while (x > 0) { if (x % 2 == 0) x--; }`. Can V = x prove termination?

**Answer:** No. x is odd from the start, so the body does not modify x, the condition stays true, and V does not decrease.

**Exercise 4.** Choose a measure for the recursive factorial function and state the precondition.

**Answer:** V(n) = n; precondition is that n is a nonnegative integer. When n = 0, return; when n > 0, the subcall has argument n − 1, which remains nonnegative and strictly decreases. Mathematical termination must be distinguished from stack exhaustion risk if n is very large on the JVM.

**Exercise 5.** For Euclid starting at `a=48, b=18`, list the values of V and explain which part proves result correctness.

**Answer:** V=b takes values 18, 12, 6, 0. The inequality `0 <= a % b < b` proves termination. The identity `gcd(a,b)=gcd(b,a mod b)` proves the GCD is preserved, allowing us to conclude the final result is right.

**Exercise 6.** In nested loops, the inner loop is reinitialized whenever the outer loop increments. Does this break the termination proof?

**Answer:** No, provided we prove each inner loop stops for fixed i and the outer loop has finitely many iterations. Lexicographic ordering can generalize this: the first component decreases on outer transitions; the second component decreases inside the inner loop.

## Key Takeaways

Proving termination with a decreasing measure has three core elements: **the measure is bounded below on an order that cannot descend infinitely**, **it strictly decreases at every continuing step**, and **input/step conditions keep the argument valid**. The measure can be a variable, an expression like search-interval length, or a multi-component tuple. Afterward, result correctness must still be proven and cost evaluated if required by the problem.
