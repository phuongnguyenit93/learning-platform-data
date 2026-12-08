# Distinguishing Partial Correctness from Total Correctness

## 1. The Problem: Is a Right Answer Enough?

When evaluating the correctness of an algorithm, two questions must be answered **separately**:

1. **If the algorithm terminates, does the result satisfy the specification?** This is the question of **partial correctness**.
2. **Is the algorithm guaranteed to terminate for all valid inputs?** When an affirmative answer is combined with partial correctness, we have **total correctness**.

A program might never produce a wrong result simply because it **never returns**. Therefore, proving that the output is right whenever it stops is not enough to prove the program actually solves the problem.

For example, a function that should return 0 gets stuck in an infinite loop. The function never returns a nonzero value; nevertheless, the caller still receives no answer. That is the gap between the two levels of correctness.

## 2. Specification via Preconditions and Postconditions

Given a program or algorithm S, a **precondition P**, and a **postcondition Q**, we write the Hoare triple:

~~~text
{P} S {Q}
~~~

- **P:** condition that must hold before running S. For example, the array is non-null and sorted; or both input numbers are positive.
- **S:** the program segment under analysis, which may contain assignments, branches, loops, function calls, or recursion.
- **Q:** condition required to hold in the final state after S **terminates normally**; for example, the result equals the greatest common divisor or the array is sorted ascending.

Under **partial correctness**, the triple above means:

> For every initial state satisfying P, **if** S terminates normally then the final state must satisfy Q.

Under **total correctness**, the requirement is stronger:

> For every initial state satisfying P, S **must terminate normally** and the final state must satisfy Q.

The definitions here consider normal termination; exceptions, runtime errors, and task cancellation must be modeled separately if they belong to the contract. For an algorithm with multiple possible executions (nondeterministic), proving total correctness usually requires that **every permitted execution** terminates and satisfies Q, unless the specification states an assumption such as scheduler fairness.

**Core relationships:**

- Total correctness ⇒ partial correctness.
- Partial correctness ⇏ total correctness.
- Partial correctness + termination proof (on the entire domain P) ⇒ total correctness.

Do not replace "if it stops" in partial correctness with "will stop"; the two statements have different logical content.

## 3. Comparing the Two Levels of Correctness

| Criterion | Partial correctness | Total correctness |
| --- | --- | --- |
| Requires clear precondition P and postcondition Q | Yes | Yes |
| Guarantees Q if the program terminates normally | Yes | Yes |
| Guarantees the program terminates for every input satisfying P | No | Yes |
| Can hold when the program loops infinitely on some inputs satisfying P | Yes | No |
| Requires proving correctness of the final state | Yes | Yes |
| Requires an additional termination proof | Not required | Required |
| Useful for | Reasoning about results, invariants, specification steps | Proving the algorithm actually finishes solving the problem |

Three situations must be distinguished:

1. **Terminates and returns a wrong result:** fails partial correctness, since there is a counterexample input satisfying P whose result violates Q; hence it also fails total correctness.
2. **Every terminating run is right, yet some valid input makes the algorithm run forever:** may be partially correct, but is not totally correct.
3. **Every valid input terminates and returns the right result:** achieves both; this is total correctness.

The word "every" is essential: succeeding on a handful of test examples does not prove total correctness across the entire input domain.

## 4. Counterintuitive Example: Partially Correct Despite Not Terminating

Consider the illustrative Java function below. This is **only an illustrative snippet**, not a complete runnable program; **do not call it with n > 0** because it will run forever:

~~~java
static int maybeStops(int n) {
    while (n > 0) {
        // n does not change: n > 0 will always remain true if initially n > 0
    }
    return n;
}
~~~

Let P be "n is any int integer" and Q be "return value ≤ 0".

- If n ≤ 0, the loop does not run, the function returns n, and Q holds.
- If n > 0, n never changes, so the loop never terminates. There is no return state to violate Q.
- Since **every normal termination** returns a nonpositive number, the function satisfies **partial correctness** for this P, Q.
- Since there exist inputs satisfying P (such as n = 1) that cause the function to run infinitely, the function is **not totally correct**.

An even more extreme case is an infinite loop with no exit: by the definition of partial correctness, the triple can hold for any Q, even a false Q, because **there is no normal termination to serve as a counterexample**. This phenomenon is called **vacuous truth**. It shows that partial correctness alone may fail to meet the goal of an algorithm that must produce an answer.

Note: partial correctness **does not mean "the program is right on part of the data."** The word "partial" refers to the proof obligation: correctness of the result **if** it stops, not the percentage of passing tests.

## 5. Proving Partial Correctness with a Loop Invariant

For a loop of the form "while B do C", a fundamental method is finding a **loop invariant I** — a predicate that holds at the start of every evaluation of condition B.

To argue partial correctness, we usually prove three obligations:

1. **Initialization:** from P and the statements before the loop, deduce that I holds before the first evaluation of B.
2. **Maintenance:** if I and B hold before the loop body, then after executing body C, I still holds.
3. **Exit:** if the loop terminates, we have I and the negation of B; from these together with statements after the loop, deduce Q.

This can be sketched as:

~~~text
P  =>  I
{I ∧ B} C {I}
I ∧ ¬B  =>  Q

=> Proves postcondition Q whenever the loop terminates.
~~~

These three obligations **do not by themselves prove the loop will terminate**. An invariant states that a property remains true during execution; an invariant can be maintained forever inside an infinite loop.

For instance, the invariant "x ≥ 0" remains true after the statement "x = x" when x is initially nonnegative; yet there is no reason to believe the loop "while (x > 0)" containing that statement will stop.

## 6. Proving Termination to Achieve Total Correctness

Alongside the invariant, we find a **decreasing variant (loop variant, ranking function)** V over program state. The most common case is V taking values in the nonnegative integers.

For each time the loop executes body C when condition B holds, we prove:

1. **Bounded below:** V ≥ 0 at the relevant states.
2. **Strictly decreasing:** V after each execution of body C is strictly smaller than V before it.
3. **Each iteration terminates finitely and raises no unspecified abnormal execution path:** so that decreasing V genuinely ties to execution progress.

There is no infinite strictly decreasing sequence of nonnegative integers. Therefore, under appropriate execution assumptions, the loop cannot run forever: eventually the loop condition must become false.

For example, consider the snippet:

~~~java
int x = n;             // Assume n >= 0
while (x > 0) {
    x = x - 1;
}
~~~

- **Invariant:** 0 ≤ x ≤ n, established at initialization and preserved.
- **Decreasing variant:** V = x. When x > 0, x decreases by exactly 1 and remains nonnegative.
- **Termination:** after n iterations (for n ≥ 0), x = 0.
- **Postcondition:** x = 0 after exiting the loop.

This is a totally correct example for precondition n ≥ 0 and postcondition x = 0. The snippet is an excerpt inside a method, not a standalone Java file.

For recursive algorithms, the idea is similar: find a well-ordered measure that decreases after **every** recursive call made. For example, n decreases to 0 in a recursive function with a proper base case. If using a nonnegative real number as a variant and only proving strict decrease, that is **not enough** because there is the infinite sequence 1, 1/2, 1/4, ...; you must prove decrease over a well-ordered set or use a stronger termination argument.

## 7. Complete Java 17+ Example: Euclid's Algorithm for GCD

Consider the problem of computing the greatest common divisor (GCD) of two positive integers a and b using Euclid's algorithm.

**Contract of gcd(a, b):**

- **P:** a > 0 and b > 0.
- **Q:** the function returns the positive integer g = gcd(a, b), the mathematical GCD of the two inputs.
- **Inputs violating P:** throw IllegalArgumentException with the specified message; outside the normal termination guarantee of P, Q.
- **Total correctness requirement:** every pair a, b satisfying P causes the function to terminate normally and return the exact g.

Create the file **GcdCorrectnessDemo.java** with the following full content:

~~~java
public class GcdCorrectnessDemo {
    public static int gcd(int a, int b) {
        if (a <= 0 || b <= 0) {
            throw new IllegalArgumentException("a and b must be positive");
        }

        int x = a;
        int y = b;

        while (y != 0) {
            int remainder = x % y;
            x = y;
            y = remainder;
        }

        return x;
    }

    public static void main(String[] args) {
        System.out.println("gcd(48, 18) = " + gcd(48, 18));
        System.out.println("gcd(17, 13) = " + gcd(17, 13));
        System.out.println("gcd(12, 12) = " + gcd(12, 12));

        try {
            gcd(0, 5);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or later from the directory containing the file:

~~~bash
javac GcdCorrectnessDemo.java
java GcdCorrectnessDemo
~~~

Exact output:

~~~text
gcd(48, 18) = 6
gcd(17, 13) = 1
gcd(12, 12) = 12
invalid: a and b must be positive
~~~

We will prove two independent parts: **preserving the right result if it stops**, and **guaranteed to stop**.

### 7.1. Part A — Proof of Partial Correctness

Choose the invariant I at the start of each iteration:

- x > 0.
- y ≥ 0.
- gcd(x, y) = gcd(a, b), where a, b are the original input parameters.

**Initialization:** since a > 0 and b > 0, after the two assignments x = a, y = b, all three clauses of I hold.

**Maintenance:** assume I holds and the loop condition y != 0 holds. Since y ≥ 0, we have y > 0. Java computes "remainder = x % y"; with x > 0 and y > 0, we have 0 ≤ remainder < y. After the assignments x = y, y = remainder, we still have x > 0 and y ≥ 0. Euclid's identity:

~~~text
gcd(x, y) = gcd(y, x mod y), for x > 0 and y > 0
~~~

proves that the GCD is unchanged after each step. Thus I is preserved.

**Upon exit:** the condition y != 0 is false, meaning y = 0. From the invariant:

~~~text
gcd(x, 0) = x = gcd(a, b)   (since x > 0)
~~~

Since the function returns x, postcondition Q holds **if the loop terminates**. This is the proof of partial correctness.

### 7.2. Part B — Proof of Termination

Choose **V = y** as the decreasing variant:

- From the invariant, y ≥ 0.
- Every time the loop is entered, y > 0.
- After the remainder operation, the new y equals old x mod old y, so 0 ≤ new y < old y.
- All arithmetic on positive `int` values is valid: remainder with a positive divisor never encounters division by zero inside the loop body, and the assignments never overflow.

Because V is a nonnegative integer and strictly decreases after each iteration, the loop must stop. Once it stops, the proof in Part A guarantees the result is the GCD. **Thus Euclid's algorithm is totally correct on the domain a > 0, b > 0.**

Execution trace for input (48, 18):

| Point in time | x | y (V) | Condition y != 0 |
| --- | ---: | ---: | --- |
| Initial | 48 | 18 | True |
| After iteration 1 | 18 | 12 | True |
| After iteration 2 | 12 | 6 | True |
| After iteration 3 | 6 | 0 | False; return 6 |

The trace table only **illustrates** the argument. The general proof lies in the invariant and decreasing variant, not in an example with three iterations.

## 8. Relationship Between Termination Proofs and Computational Cost

Within **correctness and cost**, two further issues should be separated:

- **Termination proof:** answers "is it guaranteed to stop?"
- **Complexity analysis:** answers "how many steps, how much time, or how much memory are needed as input size grows?"

A nonnegative integer variant decreasing by at least 1 per iteration can give an upper bound on the iteration count equal to its initial value. However, to get a tighter bound, the actual rate of decrease must be analyzed.

In Euclid's algorithm, V = y suffices to prove termination. For a tighter time bound, use the fact that remainders shrink rapidly: after an initial normalization step if needed, in at most two remainder operations, the remainder under consideration drops below half its previous value. Hence the number of iterations is **O(log(min(a, b) + 1))**; each iteration has a fixed number of `int` operations, and only O(1) auxiliary memory is needed.

Do not infer that "having an invariant implies automatic termination," nor conclude an O(log n) bound merely from a decreasing variant. **Proving correctness, proving termination, and proving complexity** are three related but distinct tasks.

Note when moving to arbitrary-precision integers: the cost of a remainder operation depends on the bit length of the operands; then each division cannot automatically be treated as O(1) in bit length as in the fixed machine-word integer model.

## 9. Counterexample: Terminates Yet Returns Wrong Output

A termination proof **cannot replace** a postcondition proof. Consider this illustrative snippet:

~~~java
int x = n;            // Assume n >= 0
while (x > 0) {
    x = x - 2;
}
// Desired postcondition: x == 0
~~~

- If n = 4, x passes through 4, 2, 0: the loop stops and x = 0.
- If n = 3, x passes through 3, 1, -1: the loop still stops, yet x != 0.
- With P as n ≥ 0 and Q as x = 0, the program is **not partially correct** because n = 3 is a counterexample; hence it is also **not totally correct**.
- If the precondition is changed to "n is a nonnegative even integer," an argument can prove total correctness: x stays nonnegative and even whenever entering the loop, decreasing by 2 down to 0. That is a **different specification**, not a way to prove the old program right for all nonnegative numbers.

This example shows three aspects must align: **input domain P**, **postcondition Q**, and **actual behavior of algorithm S**. Never "patch" a proof by arbitrarily altering the problem's specification.

## 10. Total Correctness of Recursive Functions and Real Programs

For recursion, a partial correctness proof can rely on the induction hypothesis that subcalls return right answers if they terminate. To prove total correctness, we must add that every recursive branch advances toward a base case under a well-ordered measure, such as n decreasing within the nonnegative integers.

In real programs, keep the following boundaries in mind:

- **Preconditions matter:** for `gcd` above, negative numbers and zero are rejected via an exception. The stated total correctness proof applies only to a > 0, b > 0; to support negatives or 0, the input domain must be redesigned and re-proven.
- **Exceptions or errors:** in a contract involving exceptions, both the normal postcondition and exceptional postcondition must be specified. Throwing an unexpected exception must not count as "terminated successfully."
- **Environment and blocking waits:** reading from a network, waiting for locks, or concurrent processing can depend on external actors. A termination proof may have to assume external resources, schedules, or operations complete.
- **Execution limits:** an algorithm may terminate mathematically yet exceed a specific environment's time, memory, or stack limits; distinguish theoretical specification from operational limits.
- **Nondeterminism:** if an algorithm permits multiple execution paths, one terminating and right path does not suffice to prove all paths terminate and are right.

These notes help state the proof's scope honestly: which algorithm, which inputs, which execution model, and which normal/exceptional contract are under consideration.

## 11. Practical Workflow When Evaluating an Algorithm

**Step 1 — Write down P, Q, and the required termination mode.** For instance, inputs are two positive integers and output is the GCD; or an ascending array and the returned index matches the key.

**Step 2 — Prove partial correctness.** For loops, find invariant I, then verify initialization, maintenance, and deriving Q upon exit. For recursion, build a clear inductive argument.

**Step 3 — Prove termination.** Find a variant/ranking function, show it lies in a well-ordered set and strictly decreases after each appropriate step. Check every reachable branch.

**Step 4 — Conclude total correctness if both parts succeed.** Succeeding in only one part does not justify concluding total correctness.

**Step 5 — Analyze cost separately.** Iteration counts, complexity, auxiliary memory, and resource limits. Use the termination proof to assist analysis without conflating the two tasks.

**Step 6 — Test input classes.** For example: minimum values, boundary values, cases where the loop guard fails immediately, cases running many iterations, invalid inputs. Testing helps catch counterexamples yet does not replace a proof for all inputs in P.

Quick self-check table:

| Statement | True or false? | Why? |
| --- | --- | --- |
| "The function always returns the right answer if it returns; hence it is totally correct." | False | Has not proven every valid input terminates |
| "The function stops on every input; hence it is totally correct." | False | Could stop and return something violating Q |
| "Proven I is preserved and I ∧ ¬B implies Q." | Insufficient | Gives only partial correctness; still needs termination proof |
| "There is a nonnegative integer variant strictly decreasing each iteration." | Sufficient to infer loop termination under suitable execution conditions | Does not by itself prove Q |
| "Partially correct and proven to terminate for all inputs satisfying P." | True | Sufficient to conclude total correctness under the stated contract |

## 12. Guided Self-Practice Exercises

**Exercise 1.** Given a linear search algorithm for an element in a finite array, write P and Q; prove via an invariant that traversed elements all differ from the key while not yet found; use the number of unexamined elements as the decreasing variant. Clearly separate the valid "not found" case from invalid `null` input.

**Exercise 2.** Given the loop snippet "while (n > 0) { n = n / 2; }" with `int` n, prove total correctness under P: n ≥ 0, Q: n = 0. Hint: invariant n ≥ 0; when n > 0, integer division by 2 gives a nonnegative number strictly smaller than n, so use n as the variant.

**Exercise 3.** An algorithm with postcondition Q passes testing on 10,000 datasets yet has one non-terminating execution path while precondition P holds. Can it be called totally correct? **No**: a single non-terminating counterexample refutes universal termination. To call it partially correct, one must also ensure *every* normal termination satisfies Q, not just 10,000 samples.

**Exercise 4.** Consider the loop decrementing x by 2 in Section 9. Identify a precondition P strong enough for Q to be x = 0, or keep P as x ≥ 0 and revise Q to "x equals 0 or -1". Re-prove the invariant and exit condition for the chosen contract.

**Key takeaway:** **partial correctness = if it terminates then the result is right**; **total correctness = guaranteed to terminate and the result is right**. For loops, an **invariant** is the central tool for proving the postcondition, while a **decreasing variant** is the central tool for proving termination. Only both proofs combined guarantee the algorithm finishes solving the problem according to specification.
