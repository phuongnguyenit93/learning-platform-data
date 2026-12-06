# Loop variants and termination arguments

A program may produce the right result whenever it terminates yet still fail to meet requirements if there is an input that causes it to run forever. Therefore, a correctness proof must examine both the result and termination. A **variant function**, also called a ranking function, provides a systematic way to reason: each iteration step decreases a quantity belonging to a domain that has no infinite decreasing chain.

In mathematical foundations for computer science, this technique connects induction, invariants, and algorithm correctness. The lesson presents how to choose a variant function, prove it decreases, apply it to loops and recursion, and handle algorithms with nested loops.

## 1. Correctness and termination

When analyzing a program, two questions must be distinguished:

- **Partial correctness:** if the program starts in a state satisfying the precondition and terminates, then the final state satisfies the postcondition.
- **Termination:** the program actually terminates after finitely many steps for every input state in the required domain.

When both properties hold, we can conclude the program is **totally correct** with respect to the given specification.

For example, the following loop may never terminate if \(n\) is a negative integer:

~~~text
i = n
while i != 0:
    i = i - 1
~~~

If \(n\ge 0\), the loop terminates after \(n\) iterations. If \(n<0\), the value \(i\) keeps decreasing and never equals 0. Therefore, to prove termination, one must state the appropriate input domain or precondition clearly.

A proof that "if the loop terminates then the result is right" does not yet answer whether the loop terminates.

## 2. What is a variant function?

A **variant function** assigns to each executing state a value measuring progress toward termination. We usually denote:

\[
V:S\rightarrow\mathbb{N}
\]

Where \(S\) is the set of states that can occur during execution and \(\mathbb{N}\) is the set of natural numbers, taken here as \(\mathbb{N}=\{0,1,2,\ldots\}\).

To use \(V\) to prove a loop terminates, one must prove:

1. **Well-defined:** \(V\) has a value at every state where the loop can continue.
2. **Non-negative:** \(V(s)\in\mathbb{N}\) at those states.
3. **Strictly decreasing:** after each iteration, if the loop continues then \(V(s')<V(s)\).

These three conditions guarantee there cannot be infinitely many iterations. Each step decreases a natural number by at least 1 unit; there is no infinite strictly decreasing sequence of natural numbers.

For example, the sequence:

\[
7,6,5,4,3,2,1,0
\]

can strictly decrease yet contains only finitely many elements. One cannot keep picking smaller natural numbers forever after reaching 0.

### Why must a well-ordered domain be chosen?

Knowing only that a quantity decreases is insufficient. If the quantity can take any integer, the sequence:

\[
3,2,1,0,-1,-2,-3,\ldots
\]

decreases forever without terminating.

Even a quantity that is always positive yet real-valued is insufficient. The sequence:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

strictly decreases and is always positive yet has infinitely many elements. Therefore, the codomain of a variant function must be **well-founded**: there exists no infinite strictly decreasing chain. Natural numbers with the usual order are the most commonly used domain.

In more complex proofs, another set with a well-founded order relation may be used. For nested loops, tuples of natural numbers with lexicographic order are also a useful choice.

## 3. Procedure for proving loop termination

For a loop of the form:

~~~text
while B:
    C
~~~

one can proceed in the following sequence:

1. Identify the precondition and the states through which the loop can pass.
2. Choose a quantity \(V\) depending on the state.
3. Prove that when condition \(B\) holds, \(V\) is well-defined and belongs to a well-founded domain.
4. Prove that after executing the loop body \(C\), if the loop continues then the new value of \(V\) is smaller than the old value.
5. Conclude the loop can execute only finitely many times, so eventually condition \(B\) becomes false.

This argument assumes each execution of the loop body also terminates. If the loop body contains function calls or other loops, one must prove separately that those parts terminate.

When needing to prove the result as well, combine the variant function with a loop invariant. The invariant helps establish conditions that hold throughout the process; the variant function helps prove the process cannot continue infinitely.

## 4. Example: countdown loop

Consider the program:

~~~text
countdown(n):
    i = n
    while i > 0:
        process(i)
        i = i - 1
~~~

Assume input \(n\in\mathbb{N}\).

**Choose the variant function:**

\[
V(i)=i
\]

While the loop runs, the condition \(i>0\) ensures \(V(i)\) is a positive natural number.

**Prove decrease:**

After one iteration:

\[
i'=i-1
\]

Since \(i>0\), we have:

\[
V(i')=i-1<i=V(i)
\]

**Conclusion:** \(V\) is a non-negative natural number and strictly decreases after each iteration. Because there is no infinite strictly decreasing sequence of natural numbers, the loop must terminate. Upon exiting the loop, the condition \(i>0\) is false, i.e., \(i\le 0\). Combined with the invariant \(i\ge 0\), we have \(i=0\).

In this example, \(i\) is both the control variable and the variant function. In other programs, the quantity measuring progress may be a more complex expression and need not appear directly in the source code.

## 5. Example: Euclidean algorithm for greatest common divisor

The iterative Euclidean algorithm finds the greatest common divisor of two non-negative integers \(a,b\), with \(b>0\):

~~~text
gcd(a, b):
    while b != 0:
        r = a % b
        a = b
        b = r
    return a
~~~

In each iteration, the remainder \(r\) satisfies:

\[
0\le r<b
\]

Choose the variant function:

\[
V(a,b)=b
\]

Initially \(a,b\ge0\). After the update, \(a'=b\ge0\) and \(b'=r\ge0\), so \(a,b\) remain non-negative. This is an invariant of the algorithm. When the loop condition holds, \(b\ne0\); combined with \(b\ge0\), we have \(b>0\), so \(V\) is a positive natural number.

After one iteration, the new value of variable \(b\) is \(r=a\bmod b\). From the property of division with remainder:

\[
0\le V(a',b')=b'=r<b=V(a,b)
\]

Therefore \(V\) strictly decreases in each iteration. The loop terminates after finitely many steps when \(b=0\).

This argument proves termination. To prove the returned result is the greatest common divisor, an additional preservation argument is needed:

\[
gcd(a,b)=gcd(b,a\bmod b)
\]

This equality shows each update step keeps the greatest common divisor unchanged. When the loop terminates, \(b=0\), so \(a\) is the original greatest common divisor. Thus, the variant function proves termination, while the mathematical invariant proves the result.

## 6. Variant functions in recursion

A recursive function terminates when subcalls progress toward a base case and cannot produce an infinitely deep call chain.

For example, the factorial function:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

With precondition \(n\in\mathbb{N}\), choose:

\[
V(n)=n
\]

If \(n=0\), the function enters the base case and makes no further recursive calls. If \(n>0\), the next call receives \(n-1\), satisfying:

\[
0\le n-1<n
\]

Therefore, the argument of each recursive call strictly decreases in the set of natural numbers. After finitely many decreases, it reaches 0 and terminates.

For recursion with multiple subcalls, one must ensure every recursive branch has a decreasing measure. If each call spawns only finitely many subcalls and there is no infinite recursive branch, the call tree will be finite. The decrease condition on every subcall is the core part of this argument.

## 7. Nested loops and lexicographic order

With nested loops, one variable may increase or be reset when an outer loop advances. Therefore, there is not always a single variable that decreases at every step.

Consider the structure:

~~~text
i = 0
while i < n:
    j = 0
    while j < m:
        process(i, j)
        j = j + 1
    i = i + 1
~~~

Assume \(n,m\in\mathbb{N}\). To track the progress of both loops, consider the pair:

\[
V(i,j)=(n-i,\ m-j)
\]

and use lexicographic order on pairs of natural numbers. Under this order, \((u_1,u_2)\) is greater than \((v_1,v_2)\) if:

- \(u_1>v_1\); or
- \(u_1=v_1\) and \(u_2>v_2\).

During one pass of the inner loop, \(i\) stays the same while \(j\) increments by 1, so the first component is unchanged and the second component \(m-j\) decreases by 1.

One can view the state at the start of each outer-loop pass (after setting \(j=0\)) as a comparison checkpoint. Within the same outer-loop pass, each step of the inner loop decreases the second component by 1. When the inner loop finishes, the outer loop increments \(i\) and the next pass resets \(j\) to 0; at the checkpoint starting the new pass, the first component \(n-i\) has decreased by 1. The second component is reset to \(m\), yet that does not affect lexicographic order because the first component decreased.

Pairs of natural numbers with lexicographic order are well-founded, so there is no infinite lexicographically decreasing chain. The nested loops terminate.

One can read this argument on two levels: for each fixed value of \(i\), the inner loop terminates because \(m-j\) decreases; then each pass of the outer loop decreases \(n-i\) and there are only finitely many such passes.

When \(m=0\), the inner loop executes zero times; the outer loop still increments \(i\) up to \(n\). When \(n=0\), the entire structure executes zero iterations. These boundary cases also terminate.

With multiple nested levels, one can use a \(k\)-tuple of natural numbers and the corresponding lexicographic order, provided it is proved that each step decreases the first priority component that changes.

## 8. Roles of invariants and variant functions

Invariants and variant functions answer two different questions:

| Tool | Question | What must be proved |
|---|---|---|
| Loop invariant | What always holds while running? | True before the loop, preserved after each iteration |
| Variant function | Why can the loop not run forever? | Belongs to a well-founded domain and strictly decreases each step |

For example, with the countdown loop:

- Invariant: \(0\le i\le n\).
- Variant function: \(V(i)=i\).

The invariant confirms \(i\) always stays in a valid domain and supports the conclusion when the loop exits. The variant function proves the number of iterations is finite.

A decreasing quantity does not replace the invariant needed to prove the result. Similarly, a preserved invariant does not by itself prove the loop terminates. A program can preserve a property while looping forever.

## 9. Common mistakes when proving termination

- **Saying only that a variable decreases:** one must specify which variable or expression decreases after each step and in which domain it decreases.
- **Failing to prove non-negativity:** an integer can decrease infinitely toward negative values.
- **Using positive real numbers as the measure:** a sequence of positive reals can decrease forever without reaching 0.
- **Checking only some iterations:** initial steps decreasing does not prove all subsequent steps also decrease.
- **Ignoring the loop condition:** one must use the continuation condition to prove the measure is valid and decreases.
- **Inspecting only one branch:** every execution path that can continue must decrease the measure.
- **Confusing an invariant with a variant function:** an invariant is preserved in truth; a variant function must decrease under the chosen order.
- **Forgetting the input domain:** the Euclidean algorithm and factorial require appropriate preconditions for the decrease argument to hold.
- **Ignoring reset updates in nested loops:** one must consider the entire control state, possibly using a lexicographic measure tuple.

## 10. Procedure for constructing a termination proof

When analyzing a loop or recursive function, follow these steps:

1. **Identify the input domain:** clearly state whether variables belong to natural numbers, integers, or another set with a well-founded order.
2. **Identify the continuation state:** find the condition causing the loop to keep running or the function to recurse.
3. **Choose the measure:** find an expression reflecting remaining work, number of unprocessed elements, problem size, or remainder.
4. **Prove the measure is valid:** at every continuing state, the measure must be well-defined and belong to the well-founded domain.
5. **Prove decrease:** examine each branch or transition type to confirm the measure strictly decreases.
6. **Conclude finitely many steps:** use well-foundedness to rule out infinite execution chains.
7. **Combine with invariants:** if the result also needs to be proved, verify the invariant and use the exit condition to deduce the postcondition.

A good choice of measure is usually tied to the remaining goal of the algorithm. If a loop processes a sequence, the number of unprocessed elements is a natural candidate; if an algorithm shrinks a problem, subproblem size is usually a candidate; if Euclid's loop computes remainders, the current remainder is a candidate.

## 11. Self-check

**Exercise 1.** Why can we not use \(V(x)=x\) over the entire set of integers to prove a loop always terminates when each step decreases \(x\) by 1?

Because the integers have no lower bound. The sequence \(3,2,1,0,-1,-2,-3,\ldots\) strictly decreases infinitely. One must add a domain condition, such as \(x\in\mathbb{N}\), and ensure the loop does not continue when \(x=0\).

**Exercise 2.** For a loop with condition \(n>0\) and each step updating \(n:=n-2\), which precondition suffices to use \(V(n)=n\) as a non-negative variant function?

The precondition that \(n\) is a non-negative even number suffices. When the loop runs, \(n>0\) and \(n\) is even so \(n\ge2\). After the update, \(n'=n-2\ge0\) and \(n'<n\). If \(n\) were allowed to be odd, the case \(n=1\) would update to \(-1\), causing the measure to leave \(\mathbb{N}\).

**Exercise 3.** In the Euclidean algorithm, why can the second number \(b\) be chosen as the variant function?

When the loop continues, \(b>0\). After the update, \(b'=a\bmod b\), and the remainder satisfies \(0\le b'<b\). Therefore \(b\) is a strictly decreasing natural number.

**Exercise 4.** Does the invariant \(0\le i\le n\) by itself prove that a loop with condition \(i<n\) that does not modify \(i\) terminates?

No. The invariant is maintained yet there is no progress. When \(i<n\), the loop can repeat infinitely. A strictly decreasing variant function is required.

**Exercise 5.** Why might nested loops need a lexicographic measure?

Because the inner loop control variable increases and then gets reset when the outer loop advances. One component of the measure tuple can increase while a higher-priority component decreases. Lexicographic order allows expressing that progress while still guaranteeing no infinite decreasing chain.

A variant function turns the intuition "each step gets closer to termination" into a checkable mathematical argument. When the measure belongs to a well-founded domain and strictly decreases at every continuing step, the program cannot execute infinitely; combined with invariants, we have the basis to prove both termination and correctness of the algorithm.
