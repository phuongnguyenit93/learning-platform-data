# Reasoning About Correctness Using Invariants and Induction

Recursion lets us describe a problem in terms of **smaller subproblems of the same form**. Yet a recursive program that looks natural—even one that passes a few examples—can still be wrong: missing a base case, shrinking insufficiently, using an accumulator with unclear meaning, or feeding a subproblem's result into the wrong formula. To trust a recursive algorithm, we need a **correctness argument** grounded in specifications, induction, and invariants.

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module develops functional thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, reasoning about side effects, and Functor/Monad concepts. Here, we view recursion as **both a definition of a computation and an implementation of it**, checking step by step whether the result matches the mathematical meaning of that computation.

**Learning objectives:** Distinguish partial correctness from total correctness; state preconditions and postconditions; construct ordinary and structural induction proofs; find invariants for accumulator-based functions; identify decreasing measures to prove termination; reason about recursion over lists, trees, and binary search; recognize Java 17 limits such as integer overflow and `StackOverflowError`; design property and regression tests that reinforce proof assumptions.

> **Key idea:** A recursion proof has two separate obligations: **(1) assuming smaller solutions are correct, the current step yields the correct result**, and **(2) smaller calls genuinely progress toward a base case**. An invariant links intermediate state such as `index`, `accumulator`, or a search interval back to the **original specification**.

## 1. "Producing Output" Does Not Mean "Correct"

Consider summing from 1 to `n`:

~~~java
static long sumTo(long n) {
    if (n == 0) {
        return 0;
    }
    return n + sumTo(n - 1);
}
~~~

At a glance, this matches \(S(n)=n+S(n-1)\). Yet calling `sumTo(-1)` sends the parameters along:

~~~text
-1 -> -2 -> -3 -> ...
~~~

and never reaches 0 under ordinary arithmetic. If `n` is too large, `long` addition can overflow or the stack can run out of space before hitting the base case.

A correctness argument cannot skip the question: **over what domain is the function defined?**

We begin with a specification:

\[
S(n)=\sum_{k=1}^{n} k,\quad n\in\mathbb{N}_0.
\]

By convention \(S(0)=0\). That specification refers only to **non-negative integers**, whereas Java's `long` also represents negative numbers and is bounded. Three separate concerns exist:

1. **Mathematical correctness:** the recursive formula computes \(S(n)\) for all \(n\ge0\).
2. **Java contract correctness:** the function rejects invalid inputs and does not overflow within the supported domain.
3. **Execution feasibility:** the JVM has enough stack, time, and memory to handle accepted inputs.

Do not treat passing tests for `n=0,1,3` as proof of all three.

## 2. Preconditions, Postconditions, and Invariants

One way to express correctness is a **contract**:

- **Precondition**: what must hold before starting.
- **Postcondition**: when a call finishes normally, what the result must satisfy.
- **Invariant**: a proposition that remains true at designated points throughout the computation.

Example for summation:

~~~text
Precondition: n >= 0, within the supported implementation domain.
Postcondition: result = 0 + 1 + ... + n.
Invariant: if an accumulator is used, acc is the sum of the processed portion.
~~~

We often write Hoare notation:

\[
\{P\}\;\operatorname{program}\;\{Q\},
\]

where \(P\) is the precondition and \(Q\) is the postcondition. A single Hoare triple ordinarily expresses **partial correctness**: if the program finishes normally from a state satisfying \(P\), the result satisfies \(Q\). To claim **total correctness**, you must also prove **the program terminates** from any state satisfying the precondition.

In a pure function, an invariant can appear as a **relation between call parameters and the original problem**. It is not reserved solely for loops with mutable variables.

## 3. Partial Correctness and Total Correctness

An algorithm can satisfy "if it returns, the result is right," yet never return. Hence we distinguish:

| Property | Question | Failure example |
| --- | --- | --- |
| Partial correctness | If it returns normally, is the value right? | Adding the wrong element |
| Termination | Do all valid inputs reach a base case? | Recursing with the same `n` |
| Total correctness | Does it both terminate and return the right result? | Missing guard for `n < 0` |
| Implementation safety | Are there overflow, stack, or resource issues? | `long` wrap; stack exhaustion |

For the same mathematical algorithm, two implementations can differ in safety. Java has no language/JVM guarantee for tail-call optimization. Therefore, even after proving calls shrink in size, a **termination proof in ideal arithmetic does not prove the JVM has enough stack for every `n` allowed by `int`**.

When specifying within Java, state bounds such as `0 <= n <= 100` for instructional recursion, or use an iterative algorithm or data structure suited to large inputs.

## 4. Three Pieces of an Induction Proof

For a recursive algorithm over natural numbers, proofs generally follow this pattern:

1. **Base case:** Prove the result is correct at the smallest size, usually `n=0` or `n=1`.
2. **Induction hypothesis:** Assume the solution for smaller subproblems is already correct.
3. **Inductive step:** Using the correct subproblem results, prove the combining formula yields the right result for the current problem.

Summation example:

\[
S(0)=0,\qquad S(n)=n+S(n-1), \ n>0.
\]

- **Base:** For \(n=0\), returns 0, matching the empty sum.
- **Hypothesis:** Assume `sumTo(n-1)` returns \(\sum_{k=1}^{n-1}k\).
- **Step:** `n + sumTo(n-1)` equals \(\sum_{k=1}^{n}k\).

Nothing in this argument permits concluding `sumTo(-2)` is correct, because the hypothesis only applies over the chosen domain.

### Why "It Calls Itself" Is Not a Proof

Writing:

~~~java
return n + sumTo(n - 1);
~~~

merely expresses an **intent to decompose the problem**. You still must verify:

- `sumTo(n-1)` receives an input satisfying the precondition.
- The subproblem is genuinely **smaller** under a well-founded measure.
- Combining `n + subresult` matches the specification formula.
- The base case returns the proper neutral value.
- Numeric types/implementation do not break the assumed semantics.

## 5. Mathematical Proof for the Sum of `n` Natural Numbers

Definition:

\[
S(n)=\sum_{k=1}^{n}k,\qquad S(0)=0.
\]

Algorithm:

~~~text
sum(0) = 0
sum(n) = n + sum(n-1), if n > 0
~~~

**Proposition:** \(\forall n\in\mathbb{N}_0,\;\operatorname{sum}(n)=S(n)\).

**Proof by induction:**

**Base step \(n=0\):**

\[
\operatorname{sum}(0)=0=S(0).
\]

**Inductive step:** Let \(n>0\). Assume:

\[
\operatorname{sum}(n-1)=S(n-1)=\sum_{k=1}^{n-1}k.
\]

Then:

\[
\begin{aligned}
\operatorname{sum}(n)
&=n+\operatorname{sum}(n-1)\\
&=n+\sum_{k=1}^{n-1}k\\
&=\sum_{k=1}^{n}k\\
&=S(n).
\end{aligned}
\]

The proposition holds for all \(n\ge0\), assuming mathematical semantics without overflow and that calls actually terminate.

Independent **termination** proof: for `n>0`, the next call has `n-1>=0` and strictly less than `n`. A strictly decreasing sequence of natural numbers cannot descend forever; eventually it reaches 0.

### A Java 17 Implementation with an Explicit Domain

~~~java
static long sumSmall(int n) {
    if (n < 0 || n > 100) {
        throw new IllegalArgumentException(
                "Demo accepts n in [0,100]");
    }
    return sumNonNegative(n);
}

private static long sumNonNegative(int n) {
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(
            (long) n, sumNonNegative(n - 1));
}
~~~

The limit of 100 is a **practical constraint**, not a mathematical bound on addition. It avoids deep stacks and ensures the sum never overflows `long` within the accepted domain. Do not infer from this that every JVM shares a fixed stack depth; safe limits depend on the execution environment.

## 6. Parameter Invariants and Decreasing Measures

Recursion typically involves **two different kinds of propositions**:

- **Domain invariant:** Every intermediate call still satisfies `n>=0`.
- **Decreasing measure** (*ranking function / variant*): A non-negative quantity that strictly decreases across every recursive branch.

For `sumNonNegative(n)`:

\[
I(n):n\ge0,\qquad \mu(n)=n.
\]

If `n>0`, the next call receives `n-1`:

\[
\mu(n-1)=\mu(n)-1<\mu(n).
\]

At base `n=0`, the algorithm returns without further recursion. Thus the algorithm terminates on non-negative natural numbers under the ideal model.

### Common Bug: Having a Base Case Without Advancing Toward It

~~~java
// Wrong: every n>0 calls again with the same parameter.
static int broken(int n) {
    if (n == 0) {
        return 0;
    }
    return 1 + broken(n);
}
~~~

The base case `n==0` exists, yet the measure `n` **does not decrease**. Starting from `n=5`, the algorithm never moves toward the base.

Another mistake:

~~~java
// Wrong for n>0 because this branch increases n:
static int wrongDirection(int n) {
    if (n == 0) {
        return 0;
    }
    return 1 + wrongDirection(n + 1);
}
~~~

Lines of code and seeing `return` do not prove termination.

## 7. Strong Induction When Multiple Subcalls Exist

Not every algorithm recurses solely on `n-1`. Fibonacci makes two calls:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\ (n\ge2).
\]

~~~java
static long fibSmall(int n) {
    if (n < 0 || n > 40) {
        throw new IllegalArgumentException(
                "Demo accepts n in [0,40]");
    }
    return fibRec(n);
}

private static long fibRec(int n) {
    if (n <= 1) {
        return n;
    }
    return Math.addExact(
            fibRec(n - 1),
            fibRec(n - 2));
}
~~~

A **strong induction** proof assumes: all `k<n` already yield the right values. For `n>=2`, both inputs `n-1` and `n-2` are smaller than `n` and non-negative; apply the hypothesis to both and add.

**Decreasing measure:** Every recursive branch decreases `n` by at least one while keeping `n` non-negative, so every branch is finite. However, call count grows very quickly—roughly exponentially in the naive implementation; **correctness and efficiency are two separate problems**.

### Strong Induction Does Not Allow Omitting Base Cases

If you only have `if(n==0) return 0` and forget `n==1`, `fibRec(1)` calls `fibRec(-1)`. With multiple branches, you must prove **every** subcall stays in the domain and **all** required base cases are present.

## 8. Factorial: Induction Proof and Overflow

Specification:

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0).
\]

On natural numbers, correctness follows directly from the recursive definition:

~~~java
static long factorialLong(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException(
                "Only accepts n in [0,20]");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(
            (long) n, factorialLong(n - 1));
}
~~~

- Base case `0! = 1`, **not 0**.
- If `factorialLong(n-1)` returns \((n-1)!\), multiplying by `n` yields \(n!\).
- Measure `n` decreases to 0.
- `20!` fits in signed `long`; `21!` exceeds it, so capping at 20 guarantees no overflow for factorial over `long`.
- For `n<0`, this definition does not apply; the function rejects the input.

If larger numbers are required, `BigInteger` prevents `long` overflow yet **does not eliminate memory/stack cost**:

~~~java
import java.math.BigInteger;

static BigInteger factorialBig(int n) {
    if (n < 0 || n > 100) {
        throw new IllegalArgumentException(
                "Recursion exercise limits n <= 100");
    }
    return factBigRec(n);
}

private static BigInteger factBigRec(int n) {
    if (n == 0) {
        return BigInteger.ONE;
    }
    return BigInteger.valueOf(n)
            .multiply(factBigRec(n - 1));
}
~~~

`BigInteger` is immutable: `multiply` produces a new result value. The function mutates no external state, making it easy to reason about. The demo cap of 100 keeps practice depth and cost small, not a limit of `BigInteger` in general.

## 9. When Does an Invariant Need to Be Stronger Than "Non-Negative Parameter"?

For a function carrying an **accumulator**, merely knowing `remaining>=0` is not enough to prove the final result. You must specify **which part of the problem the accumulator already represents**.

For example, summing list `xs` with a two-parameter helper:

~~~text
sumFrom(xs, index, acc)
~~~

The invariant must state:

\[
acc=\sum_{k=0}^{index-1}xs[k].
\]

If this relation always holds, when `index=xs.length` we deduce:

\[
acc=\sum_{k=0}^{xs.length-1}xs[k],
\]

which is the final specification.

An equivalent perspective—more flexible when starting from an arbitrary initial accumulator—is:

\[
acc+\sum_{k=index}^{n-1}xs[k]
=\text{constant target sum}.
\]

This is the idea of **preserving an expression across every call**. As a step advances `index` and adds the element to `acc`, the two parts shift oppositely while their sum stays invariant.

Next, we write code and prove the invariant step by step rather than vaguely stating "`acc` is the sum so far" without specifying the index range.

## 10. Proving an Accumulator-Based Sum Algorithm

Another recursive formulation carries the partial result along:

~~~java
import java.util.Objects;

static long sumArray(int[] xs) {
    Objects.requireNonNull(xs, "xs");
    return sumFrom(xs, 0, 0L);
}

private static long sumFrom(
        int[] xs,
        int index,
        long acc
) {
    if (index == xs.length) {
        return acc;
    }
    return sumFrom(
            xs,
            index + 1,
            Math.addExact(acc, (long) xs[index])
    );
}
~~~

Assume array `xs` is not modified during computation, and the sum of elements fits within `long` without intermediate additions overflowing. We want to prove:

\[
\operatorname{sumArray}(xs)
=\sum_{k=0}^{n-1}xs[k],
\quad n=xs.length.
\]

**Relational invariant:**

\[
I(index,acc):
\quad 0\le index\le n
\quad\land\quad
acc=\sum_{k=0}^{index-1}xs[k].
\]

At `index=0`, the empty prefix sum is 0, so `acc=0` satisfies the invariant.

**Transition step:** Assume `index<n` and the invariant holds. The function passes:

\[
index'=index+1,
\qquad
acc'=acc+xs[index].
\]

By the hypothesis:

\[
\begin{aligned}
acc'
&=\sum_{k=0}^{index-1}xs[k]+xs[index]\\
&=\sum_{k=0}^{index}xs[k].
\end{aligned}
\]

Thus the invariant holds at the next call. At `index=n`, the function returns `acc`, and the invariant gives:

\[
acc=\sum_{k=0}^{n-1}xs[k],
\]

matching the postcondition.

**Termination:** Measure \(\mu=n-index\) is a natural number. When not at the base case, `index<n` so \(\mu>0\); the next call increases `index` by 1, decreasing \(\mu\) by 1. Eventually `index=n` and the function stops.

### Why Is Stating the Numeric Domain Important?

`Math.addExact` throws `ArithmeticException` if addition overflows `long`. When an intermediate addition exceeds the limit, the call does not return normally, so the postcondition "returns the mathematical sum" does not apply to that input under this contract.

For arrays containing both negative and positive integers, **a final sum fitting in `long` does not guarantee every prefix sum fits in `long`** in the general problem over `long` values. Here elements are `int` and a Java array has bounded length, letting us bound prefix sums; when generalizing to `long[]` or multi-part sources, choose `BigInteger` or an explicit overflow contract.

### Equivalent Invariant with the Unprocessed Part

Let the target sum be:

\[
T=\sum_{k=0}^{n-1}xs[k].
\]

Then the relation:

\[
acc+\sum_{k=index}^{n-1}xs[k]=T
\]

makes it obvious that **no element is dropped or double-counted**. A valid transition removes `xs[index]` from the trailing suffix sum and adds it to `acc`.

## 11. From Recursive Invariant to Loop Invariant

Tail recursion often has an equivalent loop structure:

~~~java
import java.util.Objects;

static long sumLoop(int[] xs) {
    Objects.requireNonNull(xs);

    int index = 0;
    long acc = 0L;

    while (index < xs.length) {
        acc = Math.addExact(
                acc, (long) xs[index]);
        index++;
    }

    return acc;
}
~~~

At the **start of each iteration**, the invariant remains:

\[
0\le index\le n,\quad
acc=\sum_{k=0}^{index-1}xs[k].
\]

Three-step proof:

1. **Initialization:** `index=0`, `acc=0`, right for the empty sum.
2. **Maintenance:** the loop adds `xs[index]` and increments `index`, preserving the invariant.
3. **Termination:** loop condition `index<n` is false; combined with `index<=n` from the invariant, `index=n`; therefore `acc=T`.

The **termination measure** is still \(n-index\). Thus the loop invariant and the accumulator-recursion invariant are essentially **the same semantic relation**, differing only in control flow.

In Java, a loop is usually safer when the element count is large because it does not allocate a stack frame per element. **Java/JVM does not guarantee tail-call optimization**, so never deduce from the words "tail recursion" that stack usage is \(O(1)\).

## 12. Weak Invariants vs. Strong Invariants

A statement such as "`acc` is always a valid integer" is **true yet too weak** to deduce the final sum.

A useful invariant must be strong enough to connect the **current state** to the **postcondition**.

| Candidate invariant | True? | Helps prove the result? |
| --- | --- | --- |
| `index >= 0` | True if increment logic is valid | Insufficient |
| `acc` has type `long` | Always true by type | Insufficient |
| `index <= xs.length` | True starting at 0 and incrementing by 1 | Still insufficient |
| `acc = sum of elements [0,index)` | True if each step adds the right item | **Yes** |
| `acc + sum of unprocessed suffix = initial total` | True under standard state transition | **Yes** |

If stuck looking for an invariant, **work backward from the postcondition**. At termination, we need `acc=T`. Before stopping, `acc` does not equal `T` because unprocessed elements remain; add the remaining "debt":

\[
acc+\operatorname{sum}(\operatorname{suffix})=T.
\]

Check whether this relation holds at initialization and is preserved across one step. This is **working backward from the goal** to discover invariants.

### An Illustrative Bug

~~~java
// Wrong: advances by two indices while adding only one element.
static long skipBug(int[] xs, int index, long acc) {
    if (index >= xs.length) {
        return acc;
    }
    return skipBug(
            xs, index + 2, acc + xs[index]);
}
~~~

For `xs=[1,2,3]`, the call computes `1+3=4` instead of 6. Measure `n-index` still shrinks and the function terminates; however, the **prefix-sum invariant is violated** because the element at `index+1` is skipped.

This example proves that **termination does not imply correctness**.

## 13. Recursion on Lists: Base Case Is the Empty List

An immutable list has the structure:

~~~text
List<T> = Empty | Cons(head, tail)
~~~

List sum can be defined as:

\[
\operatorname{sum}(\operatorname{Empty})=0,
\]
\[
\operatorname{sum}(\operatorname{Cons}(x,xs))
=x+\operatorname{sum}(xs).
\]

Inductive reasoning **following list structure**:

- **Base:** `Empty` has sum 0.
- **Hypothesis:** Sum of tail `xs` is computed correctly.
- **Step:** Sum of `Cons` equals `head` plus sum of `tail`, matching the definition.
- **Termination:** Each step takes a `tail` with one fewer element, eventually reaching `Empty`.

With standard Java `List`, do not blindly call `subList(1,n)` and treat it as an immutable structure: `subList` can be a **view sharing the backing collection**, affected if the source is mutated. Moreover, calling `subList` repeatedly creates many views and recursing on each list head can overflow the stack on long lists.

A practical version using a snapshot and index:

~~~java
import java.util.List;

static long sumList(List<Integer> source) {
    List<Integer> values = List.copyOf(source);
    return sumListFrom(values, 0);
}

private static long sumListFrom(
        List<Integer> values, int index
) {
    if (index == values.size()) {
        return 0L;
    }
    return Math.addExact(
            (long) values.get(index),
            sumListFrom(values, index + 1)
    );
}
~~~

Example contract: elements are non-null (rejected by `List.copyOf`); partial sums do not overflow; size is small enough for recursion within stack limits. `List.copyOf` isolates structural changes to the source after the snapshot, yet **does not guarantee an atomic snapshot if the source is concurrently mutated during copying**.

**Invariant to prove for `sumListFrom`:** The result of `sumListFrom(values,index)` equals the sum of elements in suffix `[index,size)`. From this, `sumList(values,0)` equals the sum of the entire `List`.

## 14. Structural Induction: Following the Shape of Data

Induction on natural numbers relies on `n-1`. Structural induction relies on **subcomponents of the data**.

Example finite binary tree:

~~~text
Tree =
    Leaf(value)
  | Branch(leftTree, rightTree)
~~~

Sum definition:

\[
\operatorname{sum}(\operatorname{Leaf}(x))=x,
\]

\[
\operatorname{sum}(\operatorname{Branch}(L,R))
=\operatorname{sum}(L)+\operatorname{sum}(R).
\]

Assume:

- For subtrees `L`, `R`, the sum function is correct.
- For a tree `Branch(L,R)`, the sum equals the right result for `L` plus the right result for `R`.

We deduce the parent tree result is correct. The **base case** is `Leaf`. Finite structure ensures every branch eventually reaches a `Leaf`, provided there are no cycles.

### Java 17 Model with Immutable Data Types

~~~java
import java.util.Objects;

sealed interface Tree permits Leaf, Branch {}

record Leaf(int value) implements Tree {}

record Branch(Tree left, Tree right)
        implements Tree {
    Branch {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
    }
}
~~~

Sum function:

~~~java
static long sumTree(Tree tree) {
    Objects.requireNonNull(tree);

    if (tree instanceof Leaf leaf) {
        return leaf.value();
    }

    if (tree instanceof Branch branch) {
        return Math.addExact(
                sumTree(branch.left()),
                sumTree(branch.right()));
    }

    throw new IllegalStateException(
            "Unhandled tree variant");
}
~~~

The `if (tree instanceof ...)` form runs on Java 17 without enabling preview features. Java 17 supports pattern matching for `instanceof`, whereas pattern matching in `switch` over sealed hierarchies was preview in some releases; avoid relying on preview features in standard Java 17 examples.

**Guarding invariants:** `Branch` rejects `null`, `Leaf` always carries an `int`, and records are immutable in their fields. Still, **the type definition alone does not rule out all ways to form cycles** if the hierarchy is extended with mutable classes or special mechanisms. In this lesson, we consider finite, acyclic trees built from the immutable records above.

## 15. Proving Trees Correct by Structural Induction

Let:

\[
V(t)=\text{sum of all Leaf values in tree }t.
\]

**Proposition:** For every valid finite binary tree `t`, `sumTree(t)=V(t)`, within the chosen arithmetic bounds.

**Base:** `t=Leaf(x)`. The implementation returns `x`, which is the tree's sole value.

**Step:** `t=Branch(L,R)`. Assume `sumTree(L)=V(L)` and `sumTree(R)=V(R)`. The implementation returns:

\[
\operatorname{sumTree}(L)+\operatorname{sumTree}(R)
=V(L)+V(R)=V(t).
\]

Hence the function is structurally correct.

**Termination:** Let \(\mu(t)\) be the number of nodes in the tree. Both subtrees have fewer nodes than the parent tree; every recursive path descends from parent to smaller subtree, so it terminates on finite trees.

**Stack depth:** Equals tree height, not node count. A long skewed tree can require stack depth nearly equal to node count, whereas a balanced tree has logarithmic height. Consider switching to an explicit iterative stack when depth is uncontrolled.

### Dedicated Invariant for Stack-Based Traversal

If converting recursion to a loop with `Deque<Tree> pending` and `acc`, a useful relation is:

\[
acc+\sum_{t\in pending}V(t)=V(root).
\]

Each time we pop `Leaf(x)`, we add `x` to `acc`; each time we pop `Branch(L,R)`, we replace the parent tree in `pending` with its two subtrees. Both transitions preserve the total.

Termination can be proved by the total number of **unvisited** nodes across pending trees (counted by occurrences), which strictly decreases whenever a node is popped and replaced by its two children, since remaining node count drops by one.

## 16. Trees Differ from Graphs: Cycles, Sharing, and Computation Goals

Structural induction on trees is valid only when the structure is genuinely **finite and acyclic**.

~~~text
Tree:             Cyclic graph:

   Root              A ---> B
  /    \             ^      |
 L      R            |      v
                     +------C
~~~

A function that "visits a node and recurses on every neighbor" will not terminate on a cyclic graph; the measure "subtree depth" no longer shrinks cleanly.

When processing graphs:

- You need a **`visited` set** or mechanism marking processed elements if the goal is visiting each node once.
- You must decide **sharing semantics**: is a node reachable via two paths counted once or twice?
- For a **DAG**, there are no cycles yet multiple paths can reach the same node. Pure recursion without memoization can process the same node multiple times.
- If a graph has negative/positive weights, the invariant must reflect the exact goal (unique node sum, path sum, shortest path length...), rather than reusing one tree-sum invariant everywhere.
- If using a mutable `Set` for `visited`, maintain ownership boundaries; keep mutation local or use immutable set structures returning updated state.

A graph traversal proof typically uses an invariant like:

~~~text
Every node in visited has been processed per specification.
Every reachable node needing processing is either in visited or will be
examined via the frontier (under a proved coverage condition).
~~~

**Stating "`visited` prevents repeats" is not enough**: you must also prove no node is missed, the intended meaning holds, and the algorithm terminates on finite graphs.

## 17. Recursive Binary Search: Candidate-Interval Invariant

Given an `int[] a` sorted in **non-decreasing** order (allowing duplicates), we want to find an index containing `target` or return `-1` if absent.

Instead of recursing on element count with a sum formula, we recurse on a **candidate interval**:

\[
[lo,hi)\subseteq[0,n).
\]

Where `lo` is the start index (**inclusive**) and `hi` is the end index (**exclusive**).

Key invariant:

\[
0\le lo\le hi\le n,
\]

and:

> If `target` is present in the array, then **at least one position of `target` lies inside `[lo,hi)`**, unless the algorithm has already returned a result.

This is the **candidate-coverage invariant**. Every time the interval shrinks, we must prove the discarded portion **cannot contain `target`**.

~~~java
import java.util.Objects;

static int binarySearchSorted(
        int[] sorted, int target
) {
    Objects.requireNonNull(sorted, "sorted");
    // Precondition guaranteed by caller:
    // sorted[0] <= sorted[1] <= ... <= sorted[n-1].
    return searchIn(sorted, target, 0, sorted.length);
}

private static int searchIn(
        int[] a, int target, int lo, int hi
) {
    if (lo == hi) {
        return -1;
    }

    int mid = lo + (hi - lo) / 2;

    if (a[mid] == target) {
        return mid;
    }
    if (a[mid] < target) {
        return searchIn(a, target, mid + 1, hi);
    }
    return searchIn(a, target, lo, mid);
}
~~~

### Proving Invariant Maintenance

Assume the array is sorted and `target` still has a candidate in `[lo,hi)`.

- If `a[mid]==target`, the function returns a valid index.
- If `a[mid]<target`, since the array is non-decreasing, every `a[i]` with `i<=mid` is also less than `target`. Thus discarding `[lo,mid+1)` loses no solutions, keeping `[mid+1,hi)`.
- If `a[mid]>target`, every `a[i]` with `i>=mid` is also greater than `target`. Thus `[mid,hi)` is discarded and `[lo,mid)` is kept.
- If `lo==hi`, the candidate interval is empty. By the coverage invariant, `target` is not in the array, so returning `-1` is correct.

**Termination:** `hi-lo` is a natural number. When `lo<hi`, both new intervals contain strictly fewer elements than the old interval, so the measure strictly decreases. At 0 it stops.

### Limits That Must Be Stated Explicitly

- The **sorted array precondition** is not enforced by the type `int[]`. If called on an unsorted array, the half-discarding proof ceases to hold.
- The caller must not modify the array while search runs; a data race breaks ordering and stability assumptions.
- The result is **a matching position**, not promising the first or last occurrence when duplicates exist.
- `mid = lo + (hi-lo)/2` avoids computing `lo+hi` directly, which risks overflow on large pairs. Under `0<=lo<=hi<=a.length`, the difference stays within valid index bounds.
- To accept unsorted arrays safely, you can validate sortedness at the boundary or switch algorithms. `O(n)` validation eliminates the `O(log n)` advantage of a single search; choose a clear API contract.

## 18. Euclid's Algorithm: Two-Parameter Invariant

Not every recursion has a single counting-down parameter. Euclid's algorithm for greatest common divisor uses **two parameters**:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0,
\]

provided \(a,b\) are non-negative integers, not both 0.

Specification:

\[
\gcd(a,b)=\text{greatest positive common divisor of }a,b.
\]

Implementation:

~~~java
static int gcd(int a, int b) {
    if (a < 0 || b < 0 || (a == 0 && b == 0)) {
        throw new IllegalArgumentException(
                "a,b must be non-negative and not both 0");
    }
    return gcdNonNegative(a, b);
}

private static int gcdNonNegative(int a, int b) {
    if (b == 0) {
        return a;
    }
    return gcdNonNegative(b, a % b);
}
~~~

### Algorithm Invariant

If \((a_0,b_0)\) is the initial pair, at every intermediate call:

\[
\gcd(a,b)=\gcd(a_0,b_0).
\]

Reason: if \(a=qb+r\) with \(0\le r<b\), a number divides both \(a\) and \(b\) **if and only if** it divides both \(b\) and \(r\); hence both pairs share the exact same set of positive common divisors.

**Base case:** `b=0`. Since `a` is non-negative and the pair is not both 0, `gcd(a,0)=a`.

**Termination:** When `b>0`, `a % b` is an integer in `[0,b)` because both arguments are non-negative. On the next call, the new second argument is strictly less than the old `b`, so measure \(b\) decreases. Eventually `b=0`.

**Java note:** Never call `Math.abs(Integer.MIN_VALUE)` to turn every negative `int` positive: the minimum `int` has no positive counterpart representable as `int`. Selecting the non-negative domain from the start avoids this pitfall and yields a clear contract.

### Trace Snippet

~~~text
gcd(48,18)
  -> gcd(18,12)
  -> gcd(12,6)
  -> gcd(6,0)
  -> 6
~~~

At each step, **the gcd of the pair stays invariant**, while the second parameter shrinks; this is a general recursion pattern: **an invariant preserves meaning, a measure preserves progress**.

## 19. Multiple Parameters and Well-Founded Orders

For some algorithms, no single simple counter decreases on every step. We can use:

- The sum of non-negative parameters, e.g., \(r+c\).
- Remaining structure size, e.g., number of unprocessed nodes.
- A lexicographically ordered pair \((m,n)\), provided every recursive step reduces the pair under a **well-founded** order over natural numbers.

For example, processing positions in a matrix can decrement remaining rows, or keep rows fixed and decrement remaining columns:

~~~text
(remainingRows, remainingColumns)

(3,5) -> (3,4)
(3,4) -> (3,3)
(3,0) -> (2,MAX_COLS)
...
~~~

When moving from one row to the next, the second component can **jump back up**, so "the sum of the two parameters decreases" fails. However, **lexicographic order** still decreases because the first component drops from 3 to 2; and while the first stays fixed, the second drops.

For \(m,n\in\mathbb{N}_0\), define:

\[
(m_1,n_1)<_{\mathrm{lex}}(m_2,n_2)
\]

if \(m_1<m_2\), or \(m_1=m_2\) and \(n_1<n_2\).

A strictly decreasing lexicographic chain on \(\mathbb{N}_0\times\mathbb{N}_0\) cannot be infinite. For multi-branch algorithms, **every subcall must be proved to decrease** under the chosen measure, not just one branch.

### Well-Foundedness Does Not Automatically Apply to Real Numbers

If we take positive real numbers and halve repeatedly:

~~~text
1 -> 1/2 -> 1/4 -> 1/8 -> ...
~~~

we get a **mathematically infinite** descending chain that never equals 0. Thus saying "the parameter gets smaller" is **not enough**. You need a *well-founded* order or an explicit stopping threshold. In finite floating-point arithmetic, iteration may stop due to rounding/underflow, yet that is an artifact of numeric representation, **not an algorithmic proof over real numbers**.

## 20. Self-Contained Java 17 Program: From Proof to Execution

The following program brings together five illustrative computations:

1. `sumSmall(n)` with natural-number induction.
2. `sumArray(xs)` with an accumulator invariant.
3. `sumTree(tree)` with structural induction.
4. `binarySearchSorted(a,target)` with a candidate-interval invariant.
5. `gcd(a,b)` with a common-divisor invariant.

It uses **immutable data** where needed (`sealed` record `Tree`) and explicit input contracts. The program needs no libraries beyond JDK 17.

Save as **`RecursionProofWorkshop.java`**:

~~~java
import java.util.Objects;

public final class RecursionProofWorkshop {
    private RecursionProofWorkshop() {}

    // 1. Natural number induction: S(n) = n + S(n-1).
    static long sumSmall(int n) {
        if (n < 0 || n > 100) {
            throw new IllegalArgumentException(
                    "n must be in [0,100]");
        }
        return sumNonNegative(n);
    }

    private static long sumNonNegative(int n) {
        if (n == 0) {
            return 0L;
        }
        return Math.addExact(
                (long) n, sumNonNegative(n - 1));
    }

    // 2. Invariant: acc = sum(xs[0..index)).
    static long sumArray(int[] xs) {
        Objects.requireNonNull(xs, "xs");
        return sumFrom(xs, 0, 0L);
    }

    private static long sumFrom(
            int[] xs, int index, long acc
    ) {
        if (index == xs.length) {
            return acc;
        }
        return sumFrom(
                xs,
                index + 1,
                Math.addExact(acc, (long) xs[index])
        );
    }

    // 3. Structural induction over a finite binary tree.
    sealed interface Tree permits Leaf, Branch {}

    record Leaf(int value) implements Tree {}

    record Branch(Tree left, Tree right)
            implements Tree {
        Branch {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    static long sumTree(Tree tree) {
        Objects.requireNonNull(tree, "tree");

        if (tree instanceof Leaf leaf) {
            return leaf.value();
        }
        if (tree instanceof Branch branch) {
            return Math.addExact(
                    sumTree(branch.left()),
                    sumTree(branch.right())
            );
        }
        throw new IllegalStateException(
                "Unknown tree variant");
    }

    // 4. Precondition: sorted array in nondecreasing order.
    static int binarySearchSorted(
            int[] sorted, int target
    ) {
        Objects.requireNonNull(sorted, "sorted");
        return search(sorted, target, 0, sorted.length);
    }

    private static int search(
            int[] a, int target, int lo, int hi
    ) {
        if (lo == hi) {
            return -1;
        }

        int mid = lo + (hi - lo) / 2;

        if (a[mid] == target) {
            return mid;
        }
        if (a[mid] < target) {
            return search(a, target, mid + 1, hi);
        }
        return search(a, target, lo, mid);
    }

    // 5. Euclid: gcd(a,b) = gcd(b, a % b).
    static int gcd(int a, int b) {
        if (a < 0 || b < 0 || (a == 0 && b == 0)) {
            throw new IllegalArgumentException(
                    "a,b must be non-negative and not both 0");
        }
        return gcdRec(a, b);
    }

    private static int gcdRec(int a, int b) {
        if (b == 0) {
            return a;
        }
        return gcdRec(b, a % b);
    }

    private static void check(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static boolean linearContains(
            int[] sorted, int target
    ) {
        for (int item : sorted) {
            if (item == target) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) {
        // Test base case and closed-form sum formula.
        for (int n = 0; n <= 100; n++) {
            long expected = (long) n * (n + 1) / 2;
            check(sumSmall(n) == expected,
                    "Wrong sumSmall n=" + n);
        }

        int[] xs = {3, -1, 5, 0, 4};
        check(sumArray(xs) == 11L,
                "Wrong accumulator sum");
        check(sumArray(new int[0]) == 0L,
                "Empty array sum must be 0");

        Tree tree = new Branch(
                new Leaf(7),
                new Branch(
                        new Leaf(-2),
                        new Leaf(5)
                )
        );
        check(sumTree(tree) == 10L,
                "Wrong tree fold");
        check(sumTree(new Leaf(9)) == 9L,
                "Wrong Leaf base case");

        int[] sorted = {-5, 0, 2, 2, 7, 11};
        for (int target = -7; target <= 13; target++) {
            int found = binarySearchSorted(sorted, target);
            if (found == -1) {
                check(!linearContains(sorted, target),
                        "Missed target=" + target);
            } else {
                check(found >= 0 && found < sorted.length,
                        "Index out of bounds");
                check(sorted[found] == target,
                        "Index points to wrong value");
            }
        }
        check(binarySearchSorted(new int[0], 42) == -1,
                "Search on empty array");

        check(gcd(48, 18) == 6, "Wrong Euclid");
        check(gcd(0, 7) == 7, "Wrong gcd(0,7)");
        check(gcd(7, 0) == 7, "Wrong gcd(7,0)");

        System.out.println(
                "PASS: induction, invariant, termination");
    }
}
~~~

### How to Interpret the Results

- Summation is checked against the **closed-form formula** \(\frac{n(n+1)}{2}\), providing an oracle independent of the recursive definition.
- The accumulator is tested on arrays with negative numbers and 0, as well as an empty array.
- The tree is tested on `Leaf` and nested `Branch` nodes to hit both base and inductive steps.
- Binary search does not compare **exact indices** against linear search when duplicates exist; it only requires finding **a valid matching index**, or verifying `target` is absent.
- Euclid covers both a general pair and both cases where one argument is 0.

The program is a **finite test suite**, not an automated mathematical prover. Induction and invariants in earlier sections explain *why* the algorithms hold over the assumed domains; testing catches implementation bugs and forgotten assumptions.

### Execution and Resources

The recursion depth of `sumArray` grows linearly with element count. Do not use this example for huge arrays without considering the stack. For large data, `sumLoop` in Section 11 is generally more appropriate. `sumTree` has depth matching tree height; `binarySearchSorted` has logarithmic depth on sorted arrays; Euclid also takes few steps relative to input magnitudes.

## 21. Faulty Proofs Usually Start from Overly Strong Assumptions

A common logical fallacy is **assuming the very thing to be proved**.

For example:

~~~text
"sum(n) is right because sum(n-1) is right,
and sum(n-1) is right because sum(n) is right."
~~~

That is circular reasoning, not induction.

In a valid proof:

1. We have an independently proved **base case**.
2. We **only** assume correctness for **strictly smaller** cases under a well-founded relation.
3. We prove the combining step turns smaller results into the current result.
4. We prove the size/measure reduction connects down to the base case.

Another mistake is writing an overly weak hypothesis. Knowing only "`sumFrom(xs,index,acc)` returns a `long`" cannot prove it returns the right sum. The hypothesis must state the **relationship to the suffix or prefix**, not a trivial type property.

### Proofs Must Cover All Branches

~~~java
static int wrongFib(int n) {
    if (n == 0) return 0;
    if (n == 1) return 1;
    return wrongFib(n - 1) + wrongFib(n - 3);
}
~~~

You cannot apply the induction hypothesis to `n-3` when `n=2` because it becomes `-1`, outside the natural-number domain. One branch failing to preserve the precondition suffices to invalidate the entire argument.

Checklist before applying an induction hypothesis:

| Condition | What to prove |
| --- | --- |
| Domain | Are sub-inputs still valid? |
| Smaller | Does the measure strictly decrease on every sub-input? |
| Right result | Does the combining formula match the specification? |
| No hidden dependencies | Can mutated data or I/O break assumptions? |
| Base coverage | Do all branches end at a suitable base case? |

## 22. Proofs on Mathematical Integers Differ from Java Arithmetic

In mathematics, integer addition never overflows. In Java:

~~~java
int x = Integer.MAX_VALUE;
int y = x + 1;

System.out.println(y); // -2147483648
~~~

If a proof relies on properties of **unbounded** integers while the implementation uses `int` or `long`, some inputs can break the proof's meaning.

For example, the sum from 1 to `n`:

\[
S(n)=\frac{n(n+1)}{2}
\]

is true over mathematical integers. Yet in Java:

~~~java
static int sumFormulaBad(int n) {
    return n * (n + 1) / 2;
}
~~~

`n*(n+1)` is computed as `int` before division and can overflow even when the final result would fit in some cases. To make boundaries explicit:

~~~java
static long sumFormulaSafeForSmallN(int n) {
    if (n < 0 || n > 100_000) {
        throw new IllegalArgumentException(
                "n outside supported domain");
    }

    return (long) n * ((long) n + 1L) / 2L;
}
~~~

This version fixes a clear domain so `long` multiplication yields an exact result. Because it uses no recursion, it also avoids linear stack depth. To support larger `n`, check operational bounds beforehand or switch to `BigInteger`.

### Does `Math.addExact` Solve Everything?

~~~java
long total = Math.addExact(a, b);
~~~

It **detects** overflow via an exception rather than returning a silently corrupted number. It does not widen representable values; you must handle the exception or state a non-overflowing precondition.

A sound contract can state:

- **Valid inputs:** values satisfying business rules whose operations remain within `long`.
- **Result:** returns the exact sum.
- **Out-of-range inputs:** throws `ArithmeticException` or returns `Result<Overflow,Long>` per specification.

Explicitly stating both outcomes is **stronger** than vaguely claiming "the function always returns the right sum."

## 23. Proving Termination Does Not Mean No `StackOverflowError`

The summation algorithm:

~~~java
static long sumTo(int n) {
    if (n == 0) return 0L;
    return Math.addExact((long) n, sumTo(n - 1));
}
~~~

has decreasing measure `n`, so arithmetically every `n>=0` has a finite call chain. Yet on the JVM, each normal recursive call can allocate another stack frame, and a very large `n` can cause `StackOverflowError`.

Never conclude:

> "Tail recursion definitely uses O(1) stack in Java."

Java 17/JVM **does not guarantee** tail-call optimization as a language property. For example:

~~~java
static long sumTail(int n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sumTail(
            n - 1,
            Math.addExact(acc, (long) n)
    );
}
~~~

The recursive call is the last operation in its branch, yet can still consume stack proportional to call count.

### Three Options for Large Inputs

1. **Loop:** directly simulates `index`/`acc` within one stack frame. Usually the simplest choice for linear computations.
2. **Explicit stack/queue:** suited to tree/graph traversals, keeping depth and processing order under control.
3. **Trampoline/Continuation:** represents the next call as data executed by a driver loop, at the cost of allocations/abstractions that may reduce readability.

An algorithmic proof must be paired with the implementation's resource limits before claiming a production system supports all inputs of a given type.

## 24. Pure Recursion and Side Effects: What Must Inductive Steps Assume?

Functional-style recursion is easiest to prove when **each call receives stable input values and mutates no external state**. For a function with side effects, the outcome also depends on effect history.

Example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

static int recursiveWithSideEffects(
        int n,
        AtomicInteger counter
) {
    if (n == 0) {
        return 0;
    }
    counter.incrementAndGet();
    return 1 + recursiveWithSideEffects(n - 1, counter);
}
~~~

The return value equals `n` on the valid domain if `counter` is purely a side effect that does not alter the computation. Yet a complete specification must also state:

\[
\text{final counter}=\text{initial counter}+n
\]

provided no other thread modifies `counter` and `counter` does not overflow. Proving only the return value leaves **effects** unproved.

Another counterexample is reading hidden mutable state:

~~~java
static long sumMutable(
        int[] values, int index
) {
    if (index == values.length) {
        return 0L;
    }
    return values[index]
            + sumMutable(values, index + 1);
}
~~~

If another thread modifies `values[index]` while the algorithm runs, the assumption "each array element is a fixed value" fails. An invariant phrased over the **initial array** may no longer hold.

### Isolating Effects at the Boundary

~~~text
I/O / mutable sources
      |
      | snapshot + validation
      v
Immutable domain values
      |
      | pure recursion / fold
      v
Result value
      |
      | commit / output / logging
      v
I/O
~~~

Immutable data keeps inductive propositions stable. Still, taking a snapshot from a concurrently modified source requires an appropriate protocol; `List.copyOf` does not by itself guarantee atomic consistency of a mutable source while copying.

## 25. Induction for `map` on Trees

Structural induction is not limited to sums. A structure-transforming function can preserve **tree shape**:

~~~java
import java.util.function.IntUnaryOperator;

static Tree mapTree(
        Tree tree,
        IntUnaryOperator transform
) {
    if (tree instanceof Leaf leaf) {
        return new Leaf(
                transform.applyAsInt(leaf.value()));
    }

    if (tree instanceof Branch branch) {
        return new Branch(
                mapTree(branch.left(), transform),
                mapTree(branch.right(), transform)
        );
    }

    throw new IllegalStateException(
            "Unknown tree variant");
}
~~~

Assume `Tree`/`Leaf`/`Branch` are defined as in Section 14, and `transform` is a pure total function on leaf values. We want to prove:

\[
\operatorname{leaves}(\operatorname{mapTree}(t,f))
=
\operatorname{map}(f,\operatorname{leaves}(t)).
\]

In other words, leaf order and count are preserved, and each leaf value is transformed once by `f`.

**Base:** For `Leaf(x)`, the result is `Leaf(f(x))`; leaf count is one and order is unchanged.

**Step:** Assume the property holds for the left and right subtrees. `mapTree` builds a `Branch` from the two mapped subtrees; the order of left leaves followed by right leaves is preserved. Hence the property holds for the whole tree.

Familiar Functor laws follow when functions are pure and trees are compared by value:

\[
\operatorname{mapTree}(t,id)=t,
\]

\[
\operatorname{mapTree}(\operatorname{mapTree}(t,f),g)
=
\operatorname{mapTree}(t,g\circ f).
\]

Proving both laws also uses structural induction. In the example above, `mapTree` creates new tree objects even when values equal the old tree; `=` in the equations means **structural value equality**, not necessarily reference identity.

### Side Effects Make Map Laws Fragile

If `f` increments a counter or reads a clock, calling `mapTree(t,f)` changes external state; both sides of the composition equation can invoke callbacks in different orders, producing different effects. Functor/identity laws are stated for **pure transformations that are total over the domain**.

## 26. Fold: Packaging Recursive Proofs into a Template

Many recursive functions over the same structure differ only in how results are combined.

For `Tree = Leaf(value) | Branch(left,right)`, we can define a general `foldTree`:

~~~java
import java.util.Objects;
import java.util.function.BinaryOperator;
import java.util.function.Function;

static <R> R foldTree(
        Tree tree,
        Function<Integer, R> onLeaf,
        BinaryOperator<R> onBranch
) {
    Objects.requireNonNull(tree, "tree");
    Objects.requireNonNull(onLeaf, "onLeaf");
    Objects.requireNonNull(onBranch, "onBranch");

    if (tree instanceof Leaf leaf) {
        return onLeaf.apply(leaf.value());
    }
    if (tree instanceof Branch branch) {
        R left = foldTree(
                branch.left(), onLeaf, onBranch);
        R right = foldTree(
                branch.right(), onLeaf, onBranch);

        return onBranch.apply(left, right);
    }
    throw new IllegalStateException(
            "Unknown tree variant");
}
~~~

Examples:

~~~java
long sum = foldTree(
        tree,
        value -> (long) value,
        Math::addExact
);

int leafCount = foldTree(
        tree,
        value -> 1,
        Math::addExact
);

String expression = foldTree(
        tree,
        value -> Integer.toString(value),
        (left, right) -> "(" + left + "+" + right + ")"
);
~~~

These algorithms share the same **recursion shape**: handle `Leaf` directly, or recurse on both branches and combine.

### Correctness Proof Template for Fold

To prove `foldTree` computes a function `H(Tree)`:

1. Prove for `Leaf(x)` that `onLeaf(x)` equals `H(Leaf(x))`.
2. Assume the two calls on `left`/`right` yield `H(left)`/`H(right)`.
3. Prove `onBranch(H(left), H(right))` equals `H(Branch(left,right))`.
4. Prove the tree is finite so recursion stops.

This is the same structural induction pattern while separating **tree shape** from **combining semantics**. Swapping `onLeaf`/`onBranch` amounts to choosing an interpretation for the data constructors.

**Trade-off:** A general fold is helpful when several algorithms share the same structure. However, if learners do not yet understand base/step reasoning, premature abstraction can obscure invariants; prove a concrete function first before extracting the template.

## 27. Merge Sort: Stronger Induction via Two Invariants

In divide-and-conquer algorithms like merge sort, the recursive step returns not a single number, but a **sorted structure**. We want two properties:

1. **Sortedness:** The result is in non-decreasing order.
2. **Permutation:** The result contains the exact same *multiset* of elements as the input.

Proving sortedness alone is insufficient: an algorithm returning an empty list is always sorted, yet drops data. Proving permutation alone is insufficient: returning the input untouched keeps every element, yet fails to sort.

~~~text
mergeSort(xs):
  if size(xs) <= 1: return xs
  split xs into left and right, both smaller than xs
  sortedLeft  = mergeSort(left)
  sortedRight = mergeSort(right)
  return merge(sortedLeft, sortedRight)
~~~

Induction hypothesis:

- `sortedLeft`/`sortedRight` are sorted.
- They preserve the exact multisets of `left`/`right`.

For the inductive step to hold, `merge` must satisfy the contract:

- Accept **two sorted lists**, return a sorted list.
- Keep all elements from both inputs, including duplicates.
- If stability is required, preserve relative order of equal keys per comparison policy.

Because `left` and `right` partition the input, `merge`'s contract lets us conclude the combined result is both sorted **and** preserves the multiset of elements.

**Termination:** For `n>1`, splitting must create two parts of size **strictly less than `n`**; always returning `left=xs` and `right=[]` leaves one subcall unshrunk and prevents termination.

### Invariant When Merging Two Lists

If `merge` uses `i,j,out`, a helpful invariant is:

- `out` is sorted.
- `out` contains all elements from prefixes `left[0,i)` and `right[0,j)`.
- Every element in `out` is no greater than the next candidate to pick (since both inputs are sorted and the algorithm chooses the smaller front element of each suffix).

This invariant protects both **ordering** and **element preservation**. The decreasing measure of the merge loop is total unconsumed elements:

\[
(|left|-i)+(|right|-j).
\]

The more laws you need to prove, the stronger the invariant must be to cover **all postconditions**, not just one convenient property.

## 28. Induction and Memoization: Less Work, Same Formula

A pure yet slow recursive Fibonacci implementation:

~~~java
static long fib(int n) {
    if (n <= 1) {
        return n;
    }
    return fib(n - 1) + fib(n - 2);
}
~~~

accurately expresses the recurrence on natural numbers if inputs and arithmetic are valid. Adding memoization cuts repeated work while keeping the exact same result:

~~~java
import java.util.HashMap;
import java.util.Map;

static long fibMemoSmall(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
                "n outside long Fibonacci domain");
    }

    Map<Integer, Long> cache = new HashMap<>();
    return fibMemo(n, cache);
}

private static long fibMemo(
        int n,
        Map<Integer, Long> cache
) {
    if (n <= 1) {
        return n;
    }

    Long known = cache.get(n);
    if (known != null) {
        return known;
    }

    long result = Math.addExact(
            fibMemo(n - 1, cache),
            fibMemo(n - 2, cache)
    );
    cache.put(n, result);
    return result;
}
~~~

With `F(0)=0`, `F(1)=1`, `F(92)` fits in signed `long`, while `F(93)` does not. Capping at 92 avoids overflow in the example.

### Cache Invariant

For every entry \((k,v)\) in `cache`:

\[
v=F(k).
\]

- Initially, the cache is empty: the invariant holds trivially.
- On a cache hit, the returned value is right by the invariant assumption.
- On a miss, recurse on `n-1`/`n-2` and add; by induction we obtain `F(n)`, then store `(n,F(n))`, preserving the invariant.

The **decreasing measure** for uncached calls remains `n`; memoization only returns early and introduces no new call cycles.

The mutable `Map` here is a **local detail** inside one `fibMemoSmall` call and never escapes. Because valid inputs always yield the same output, the function can be considered **observationally pure** within the example's assumptions. However, turning the cache into a global mutable static field requires revisiting concurrent access, lifetime, and purity constraints.

### Never Assume Caching Is Always Correct

If the original function reads a clock, random generator, I/O, or mutable input, caching by visible parameters can change program semantics. Memoization rests on **identical full inputs yielding identical results**; that must be proved or guaranteed by contract.

## 29. When Is Induction Insufficient: Lazy Streams and Infinite Computations?

For finite data, we prove a recursive algorithm **terminates** using a decreasing measure. Yet an infinite stream of numbers like:

~~~text
0, 1, 2, 3, 4, 5, ...
~~~

has no general terminating base case for "producing the entire stream." When defining lazy structures, the goal shifts from:

> "The function finishes building the entire value and stops"

to:

> "When `k` elements are requested, the program produces the first `k` elements accurately in finite time."

That is the concept of **productivity** in corecursive definitions (*corecursion*) or lazy streams, distinct from total termination of a computation returning a finite value.

In the Java Stream API:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> firstFive =
        Stream.iterate(0, n -> n + 1)
                .limit(5)
                .toList();

System.out.println(firstFive); // [0, 1, 2, 3, 4]
~~~

`Stream.iterate` represents a potentially infinite source; `limit(5)` bounds consumption so the terminal operation takes five elements. Yet never generalize to "every lazy pipeline terminates": a `filter` that never finds a matching element on an infinite source can run forever if a terminal operation demands one.

This lesson focuses on **recursion over finite domains and computations expected to stop**. For infinite data, a different reasoning framework is needed covering productivity, fairness, short-circuiting, and side effects.

## 30. From Proofs to Testing: Property-Based Tests

An induction proof answers **why** an algorithm is right for all inputs meeting mathematical assumptions; testing verifies that the **concrete implementation** follows the formula, base cases, and those assumptions.

A good test suite should have three layers:

1. **Fixed examples:** empty, singleton, multi-element, negative/positive, duplicates.
2. **Property-based testing:** generate many in-domain inputs and check laws or independent oracles.
3. **Regression tests:** preserve minimal counterexamples from previously discovered bugs.

### Testing Accumulator Invariants and Binary Search with jqwik

The snippet below uses jqwik 1.x on the JUnit Platform (requires the project's test dependency). Place the class in the same package as `RecursionProofWorkshop` from Section 20:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.Arrays;

class RecursionProperties {

    @Provide
    Arbitrary<int[]> smallArrays() {
        return Arbitraries.integers()
                .between(-1_000, 1_000)
                .list()
                .ofMinSize(0)
                .ofMaxSize(60)
                .map(list -> list.stream()
                        .mapToInt(Integer::intValue)
                        .toArray());
    }

    @Provide
    Arbitrary<int[]> sortedArrays() {
        return smallArrays()
                .map(source -> {
                    int[] copy = source.clone();
                    Arrays.sort(copy);
                    return copy;
                });
    }

    @Provide
    Arbitrary<Integer> targetValues() {
        return Arbitraries.integers()
                .between(-1_200, 1_200);
    }

    @Property(tries = 250)
    void sumMatchesLoop(
            @ForAll("smallArrays") int[] values
    ) {
        long expected = 0L;
        for (int value : values) {
            expected += value;
        }

        long actual =
                RecursionProofWorkshop.sumArray(values);

        if (actual != expected) {
            throw new AssertionError(
                    "Wrong sum for " + Arrays.toString(values));
        }
    }

    @Property(tries = 250)
    void searchRespectsContract(
            @ForAll("sortedArrays") int[] values,
            @ForAll("targetValues") int target
    ) {
        int found =
                RecursionProofWorkshop.binarySearchSorted(
                        values, target);

        boolean contained = false;
        for (int value : values) {
            if (value == target) {
                contained = true;
                break;
            }
        }

        if (found == -1) {
            if (contained) {
                throw new AssertionError(
                        "Missed target=" + target);
            }
        } else {
            if (found < 0 || found >= values.length
                    || values[found] != target) {
                throw new AssertionError(
                        "Invalid index");
            }
        }
    }
}
~~~

**Why does the generator sort upfront?** The specification of `binarySearchSorted` requires a non-decreasing array. If the generator passes arbitrary arrays, the test violates the precondition and no longer evaluates the proved law. To test an API that validates sortedness *itself*, define a different contract first and write tests matching it.

**Why not compare the exact index with `Arrays.binarySearch`?** When duplicates exist, two implementations can return **two different yet equally valid indices**. The property must test the **semantic contract**, not enforce a specific index unpromised by the specification.

**Test scope limits:** `smallArrays` has at most 60 elements so it does not trigger deep stack errors; bounded element values do not exercise every overflow condition. Covering those boundaries requires targeted tests alongside resource/timeout awareness.

### Testing Euclid Against an Independent Oracle

A check based on `BigInteger.gcd`:

~~~java
import java.math.BigInteger;

for (int a = 0; a <= 100; a++) {
    for (int b = 0; b <= 100; b++) {
        if (a == 0 && b == 0) {
            continue;
        }

        int expected = BigInteger.valueOf(a)
                .gcd(BigInteger.valueOf(b))
                .intValueExact();

        int actual = RecursionProofWorkshop.gcd(a, b);

        if (actual != expected) {
            throw new AssertionError(
                    "Wrong GCD for (" + a + "," + b + ")");
        }
    }
}
~~~

Here we use an **independent library implementation** as an oracle. That helps catch bugs in recursive code, though a mathematical specification is still needed to know what the oracle verifies.

## 31. Good Counterexamples: Finding the Smallest Input Breaking a Hypothesis

Initial tests should probe key recursion boundaries:

| Algorithm | Minimal input | Bug easily caught |
| --- | --- | --- |
| Sum 1..n | `n=0` | Wrong base return value |
| Sum 1..n | `n=1` | Dropping first element |
| Factorial | `n=0` | Using 0 instead of 1 as multiplicative identity |
| Fibonacci | `n=2` | Calling `n-2` or `n-1` wrongly |
| Array sum | `[]` | Failing to handle empty array |
| Array sum | `[7]` | Off-by-one bug |
| Array sum | `[1,2]` | Stepping index by 2 and skipping element |
| Array sum | `[-3,3]` | Assuming sum is always non-negative |
| Tree | `Leaf(5)` | Wrong base case |
| Tree | `Branch(Leaf(1),Leaf(2))` | Traversing only one branch |
| Binary search | `[]` | Reading `a[mid]` with no elements |
| Binary search | `[7]` | Wrong `hi` boundary |
| Binary search | `[2,2]` | Assuming no duplicates |
| Binary search | `[1,5]`, target=3 | Mistaking nearest element for match |
| GCD | `(a,0)` | Wrong base case |
| GCD | `(0,b)` | Swapping parameters wrongly |

A property-based testing *shrinker* tries to reduce a large counterexample into a smaller input that **still fails the property**. For instance, a binary-search bug where `hi` is treated as inclusive in one place and exclusive in another may shrink down to a single-element array; the `sumFrom` skip-by-two bug shrinks to `[1,2]`.

### Do Not Shrink Outside Preconditions

If a property proves search over sorted arrays, the shrinker must keep the **array sorted**. If a property proves recursion over a non-empty `Tree`, the shrinker must keep a valid `Tree`, e.g., shrinking `Branch(Leaf(a),Leaf(b))` to `Leaf(a)` rather than `null`.

An invalid counterexample tests **validation**, yet cannot refute the proof of an algorithm that only claims correctness over valid inputs.

### A Regression Test Outlasts a Stack Trace Screenshot

Suppose a bug skipped the second element:

~~~java
long result = sumArray(new int[] {1, 2});

if (result != 3L) {
    throw new AssertionError(
            "Regression: do not skip element when advancing index");
}
~~~

Once fixed, keeping this test prevents regressions. Record seeds when using random/property tests for reproducibility, though **minimal fixed inputs** are more durable than seeds when generators or libraries evolve.

## 32. Reusable Proof Framework for Recursion

When tasked with proving a new recursive function, follow this workflow:

### Step A — Write the Specification Before Code

State:

- **Input domain** (`n>=0`, non-null List, finite Tree, sorted array...).
- **Expected result** via a formula, relation, or set of properties.
- **Errors and numeric bounds**: how are invalid inputs rejected? How is overflow handled?
- **Allowed side effects**: is the function pure, or does it mutate declared state?

### Step B — Choose the Recursive Structure

For natural numbers: decompose `n -> n-1` or smaller numbers.

For Lists: `Empty` or `head + tail`.

For Trees: `Leaf` or `Branch(left,right)`.

For search: candidate interval `[lo,hi)`.

For Euclid: pair `(a,b)` transitioning to `(b,a%b)`.

### Step C — Identify Base Cases

Each base case must:

1. Be recognized accurately.
2. Return the exact value required by specification.
3. Make no infinite subcalls.
4. Cover all smallest valid input shapes.

### Step D — State the Induction Hypothesis in One Clear Sentence

Examples:

- "`sumFrom(xs,index,acc)` returns the exact sum of suffix + acc."
- "`sumTree(child)` returns the exact sum of all leaves in the subtree."
- "`search(a,target,lo,hi)` finds `target` if it still lies in the candidate interval."
- "Every entry in the Fibonacci cache equals the true `F(k)`."

A statement that is **true yet too weak** will fail at the inductive step.

### Step E — Check Every Subcall

- Is the sub-input still in the domain?
- Is it smaller under the chosen measure?
- Does any branch fail to shrink?
- Can data be mutated between calls?

### Step F — Prove the Combining Step

Show explicitly:

\[
\text{Correct subresults}
\quad\Longrightarrow\quad
\text{Correct current result}.
\]

For summation, that is adding head and suffix; for merge sort, the contract of `merge`; for binary search, sortedness justifying discarding half the interval.

### Step G — Prove Termination

Find \(\mu\) over a well-founded domain:

- `n` over natural numbers.
- `size-index`.
- Unvisited node count.
- Interval length `hi-lo`.
- Euclid's `b` parameter.
- Lexicographic pairs when needed.

Prove **every recursive branch** decreases \(\mu\), and base cases block calls when no further reduction is possible.

### Step H — Check Against the Implementation Environment

Inspect `int/long` bounds, `null`, stack, mutable aliases, concurrency, resources, and exception behavior. A proof over natural numbers does not automatically prove an implementation over all `int` runs normally.

### Step I — Create Targeted Tests

Test base cases, one inductive step, boundaries, diverging branches, deep structures, duplicates, and domain errors. Use independent oracles whenever possible.

### Step J — Record What Remains Unproved

A good note might state:

> "Correct for `int[]` arrays not mutated during the call; array length is small enough not to overflow the stack. Algorithmically, every call reduces `length-index` and preserves prefix sums. To support very large arrays in production, implement a loop."

Conditional statements like that are **far more trustworthy than vague promises of 'always right'**.

## 33. Code Review Checklist for Recursive Code

| Question | What to check |
| --- | --- |
| Clear input/output specification? | Do not rely solely on method names |
| Correct base cases? | Empty, singleton, 0/1 |
| Preconditions guarded? | Negatives, null, unsorted |
| Every subcall smaller? | Strictly decreasing measure |
| Strong enough invariant? | Links current state to final output |
| Element counts preserved? | No drops/duplicates in fold/sort |
| Recursing on finite structures? | Avoid cycles, invalid graph assumptions |
| Integer overflow handled? | `addExact`, `multiplyExact`, `BigInteger` |
| Stack risk assessed? | Max depth; tail calls not guaranteed |
| Mutable data handled? | Snapshots, ownership, synchronization |
| Impure callbacks? | Call order, I/O, and side effects |
| Caching involved? | Entry invariant, keys, lifecycle |
| Concurrency involved? | Consistent data and safe publication |
| Property tests present? | Valid domain, shrinking preserves preconditions |
| Regressions from real bugs? | Small inputs, clear expected/actual |
| Using preview syntax? | Standard Java 17 syntax only |
| Simpler iterative alternative? | Pick appropriate complexity level |

**Recursion is not mandatory for every problem.** A clear loop with a proved invariant is often better when processing millions of elements. In FP, what matters most is **functions with clear contracts, minimal hidden state, and sound reasoning**, not banning every loop.

## 34. Applied Exercises: Construct Proofs, Not Just Passing Tests

Each exercise should cover at minimum: **specification**, **base case**, **hypothesis/invariant**, **maintenance step**, **termination measure**, and **implementation limits**. When asked to find a bug, give a small counterexample and explain **which proposition no longer holds**.

**Exercise 1 — Preconditions.** `sum(n) = n + sum(n-1)` has base case `n==0`. Why does `n=-1` fail an induction proof over natural numbers? Design handling for negative inputs.

**Exercise 2 — Sum induction.** Prove `sumTo(n)` computes \(\sum_{k=1}^{n}k\) for all \(n\ge0\), assuming additions do not overflow and execution resources suffice.

**Exercise 3 — Factorial base case.** Someone writes `if(n==0) return 0`. Identify the bug, a counterexample, and the right base case.

**Exercise 4 — Termination.** `f(n)` calls `f(n)` when `n>0`, with `if(n==0) return 0`. Why is this insufficient to prove termination? Propose a measure and a fix.

**Exercise 5 — Two recursive calls.** For Fibonacci, state the strong induction hypothesis and prove both arguments `n-1` and `n-2` stay in domain when `n>=2`.

**Exercise 6 — Accumulator.** For `sumFrom(xs,index,acc)`, write the prefix invariant. Why is `acc>=0` wrong or too weak when the list contains negative numbers?

**Exercise 7 — Invariant trace.** For array `[3,-1,5]`, list `(index,acc)` at each step of `sumFrom`, explaining its relation to the prefix sum.

**Exercise 8 — Measure.** Why does \(\mu=n-index\) shrink when incrementing `index` by 1? What happens if `index` advances by 2 while adding only one element?

**Exercise 9 — Loop.** Convert `sumFrom` to `while`. Prove initialization, maintenance, and termination for the same invariant.

**Exercise 10 — Linked list.** For `List=Empty|Cons(head,tail)`, prove by structural induction that `length` returns the right element count.

**Exercise 11 — Tree.** For `Tree=Leaf(v)|Branch(l,r)`, prove `sumTree` computes the right sum of leaf values.

**Exercise 12 — Iterative tree traversal.** Using `Deque<Tree> pending` and `acc` to sum leaves, propose an invariant conserving the total sum across pending trees and accumulated leaves.

**Exercise 13 — Graphs.** Why does the termination proof of tree recursion not apply directly to cyclic graphs? What extra state is needed when visiting each node once?

**Exercise 14 — Binary search.** On `[1,3,5,7,9]` with target 7, record `[lo,hi)` and `mid` at each step. Explain why each narrowing step cannot drop the target.

**Exercise 15 — Off-by-one.** In binary search using `[lo,hi)`, why must the `a[mid]<target` branch set `lo=mid+1` instead of `lo=mid`? On a single-element array, what discrepancy can cause non-termination?

**Exercise 16 — Sorted precondition.** On an unsorted array, does the same half-discarding proof hold? Should the contract or the algorithm change?

**Exercise 17 — Euclid.** Trace `gcd(48,18)`, prove the invariant \(\gcd(a,b)\) is preserved, and show `b` decreases.

**Exercise 18 — Parameter pairs.** For the matrix traversal in Section 19, explain why `remainingRows + remainingColumns` can increase across row boundaries while the lexicographic pair still decreases.

**Exercise 19 — Overflow.** Why can `n*(n+1)/2` over `int` fail even though the mathematical formula is right? Write a version with explicit domain and numeric types.

**Exercise 20 — Stack and tail recursion.** Write two array-sum versions: one tail-recursive and one iterative. Why cannot you claim both have identical stack requirements in Java 17?

**Exercise 21 — Merge sort.** Explain why "sorted output" alone is insufficient. State the two invariants `merge` needs to prove merge sort correct.

**Exercise 22 — Memoization.** For cached Fibonacci, state the invariant for every entry. If another thread writes a wrong value into the cache, does the proof still hold?

**Exercise 23 — Mapping on trees.** Prove `mapTree(t,id)=t` under structural equality. Then prove the composition law for two pure functions `f,g`.

**Exercise 24 — Property testing.** Write a generator for sorted arrays and a property for binary search. Why should you avoid comparing two specific indices when duplicates exist?

**Exercise 25 — Minimal counterexample.** For a function adding `xs[index]` and recursing with `index+2`, find the shortest array exposing a wrong result and state which invariant breaks.

**Exercise 26 — Synthesis.** Pick a recursive algorithm of your own (counting tree nodes, walking directories, binary exponentiation, or string processing) and write a proof covering **partial correctness + termination + Java limits**. Then write at least four tests covering base case, inductive step, out-of-domain input, and near-boundary input.

## 35. Reference Hints and Reasoning Guidelines

The hints below are a **verification skeleton**, not a substitute for full proofs. Learners should write out propositions at each step, state inputs/outputs, and never omit the domain.

1. **Sum domain:** Proof applies only to \(n\in\mathbb{N}_0\). `-1` moves away from 0; reject negatives or change the spec/measure.
2. **Sum to n:** Base `sum(0)=0`. From `sum(n-1)` right, `sum(n)=n+sum(n-1)` follows. Measure is `n`.
3. **Factorial:** `0! = 1`, not 0. At `n=0`, returning 0 is an immediate counterexample; for `n>0`, every product also multiplies by 0.
4. **Calling same n:** No decreasing measure; change to `f(n-1)` if the recurrence and desired result permit.
5. **Fibonacci:** Strong hypothesis for all `k<n`; when `n>=2`, both `n-1` and `n-2` are non-negative and smaller than `n`.
6. **Accumulator:** \(acc=\sum_{k=0}^{index-1}xs[k]\). With negative numbers, `acc` can be negative; "`acc>=0`" is false or insufficient.
7. **Trace:** `(0,0) -> (1,3) -> (2,2) -> (3,7)`; each `acc` equals the prefix sum of length `index`.
8. **Measure:** `n-index` drops by 1 when `index` rises by 1. Advancing by 2 while adding one still shrinks the measure yet breaks the **prefix-sum invariant**.
9. **While:** Initialize `(0,0)`; maintain via `acc+=xs[index];index++`; terminate at `index=n`, implying `acc` is the sum.
10. **List length:** `length(Empty)=0`; `length(Cons(x,xs))=1+length(xs)`; apply hypothesis to `tail`.
11. **Tree:** `Leaf(v)` returns `v`; `Branch(l,r)` returns the sum of two correct subtrees; node count drops on each branch.
12. **Pending:** \(acc+\sum_{t\in pending}V(t)=V(root)\), counting pending subtrees by their occurrences in the frontier.
13. **Cycles:** Edges can revisit a node; need `visited`/frontier and a measure for remaining finite unvisited nodes.
14. **Binary search:** Start `[0,5)`, mid=2 gives 5 <7 so `[3,5)`, mid=4 gives 9 >7 so `[3,4)`, mid=3 gives 7, return 3.
15. **Off-by-one:** Since `a[mid]<target`, `mid` cannot be the answer. Keeping `mid` on a length-1 interval can loop without shrinking.
16. **Unsorted:** No justification for discarding half the interval; validate sortedness or use linear search / another algorithm.
17. **Euclid:** `(48,18)->(18,12)->(12,6)->(6,0)`. Common divisors stay invariant from `(a,b)` to `(b,a%b)`; `b` decreases.
18. **Lexicographic:** Advancing a row decreases the row component, so the pair decreases even when column resets to a larger value.
19. **Overflow:** `int` multiplies in 32-bit range before division; cast to `long` prior to multiplying within appropriate `n` bounds, or use `BigInteger`.
20. **Tail recursion:** Same invariant translates to `while`; JVM/Java does not promise tail-frame elimination.
21. **Merge sort:** Sortedness + permutation/multiset preservation; `merge` must preserve both ordering and multiplicities.
22. **Cache:** Every `cache[k]` equals `F(k)`; if an entry is corrupted, cache hits lose their inductive basis.
23. **MapTree:** Base `Leaf` and step `Branch`. Identity preserves each leaf; composition applies `g(f(x))` at `Leaf` and hypothesis on subtrees. Compare by value, not reference.
24. **Binary property:** Generate List then sort; if returning an index, verify it is in bounds and holds `target`; if `-1`, linear contains must be false. Duplicates allow multiple valid indices.
25. **Skip bug:** `[1,2]` yields 1 instead of 3. The relation `acc=prefix sum [0,index)` breaks after incrementing `index` by two.
26. **Custom:** Include clear pre/post, base/step, well-founded measure, progress on all branches, and explicit stack/overflow/mutation/concurrency caveats.

## 36. Summary: Invariants State What Always Holds; Induction Explains Why

We can visualize the proof workflow as follows:

~~~text
SPECIFICATION (domain + result)
          |
          v
 CHOOSE RECURSIVE STRUCTURE
          |
          +--> Base case: right per spec?
          |
          +--> Recursive step:
          |      sub-inputs valid?
          |      hypothesis strong enough?
          |      combining step right?
          |
          +--> Invariant:
          |      meaning of intermediate state
          |      preserved across transitions?
          |
          +--> Termination:
          |      well-founded measure shrinks on all branches?
          |
          v
    TOTAL CORRECTNESS
  (in stated model/domain)
          |
          v
 IMPLEMENTATION CHECKS
  overflow, stack, aliases, I/O, concurrency
          |
          v
 PROPERTY TESTS + REGRESSION TESTS
~~~

**Three pillars of recursive reasoning** to remember:

- **Induction** connects the correctness of base cases and subproblems to the correctness of the whole problem.
- **Invariants** connect intermediate parameters/states to the target output, especially with accumulators, index intervals, node queues, or caches.
- **Decreasing measures** prove calls cannot continue forever within a well-founded domain, provided every branch progresses toward a base case.

For summation, `index`/`acc` proves no element is missed. For trees, structural induction proves sums, maps, and folds. For binary search, `[lo,hi)` must always retain every remaining candidate. For Euclid, the pair changes yet `gcd` remains invariant. For merge sort, both **sortedness** and the **multiset of elements** must be preserved. These ideas extend beyond any single language or snippet.

**Remember:** Never prove correctness by saying "it works because it calls itself." State precisely **what holds at the base, what is assumed for smaller problems, what stays invariant across transitions, and why smaller problems terminate**. In Java 17, layer on implementation checks for arithmetic, stack, `null`, finite structures, and mutable data; a proof over mathematical integers does not conjure infinite JVM resources. When inputs are immutable and functions pure, inductive arguments stay stable. When effects exist, capture them in the specification or isolate them at boundaries, then pair proofs with targeted tests.
