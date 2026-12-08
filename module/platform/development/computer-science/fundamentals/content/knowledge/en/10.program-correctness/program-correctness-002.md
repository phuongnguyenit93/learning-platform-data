# Partial Correctness, Termination, and Total Correctness

A program can return the exact right result when it halts, yet loop infinitely on some inputs. Another program always halts, yet sometimes returns wrong answers. When evaluating an algorithm, **correctness of results** and **ability to complete computation** are two independent requirements that must both be proven.

For example, a function computing the sum from 1 to n may return \(\frac{n(n+1)}2\) rightly on test inputs. That does not prove the function never runs forever or returns rightly for every valid n. To address this, computer science separates three concepts:

- **Partial correctness:** If the program starts in a state satisfying the precondition and **terminates normally**, the final state satisfies the postcondition.
- **Termination:** For inputs belonging to the prescribed domain, the program **does not run infinitely**; it reaches a specified form of termination.
- **Total correctness:** The program both **terminates** and **satisfies the postcondition** across the entire required input domain.

This lesson belongs to the **Program Correctness** chapter within computer science fundamentals: using logic, induction, invariants, state transition systems, and algorithm analysis to build software with predictable behavior. These techniques connect to programs running on operating systems, operations on data structures, data queries, and operations that may fail or become unresponsive.

## 1. Starting with a Specification: What Must the Program Do?

We cannot say a program is “correct” without specifying **correct with respect to which requirement**. A specification typically consists of:

- **Precondition** \(P\): property of state and inputs before execution.
- **Program** \(C\): statements or state transition rules.
- **Postcondition** \(Q\): property that must hold when the program completes normally.
- **Termination and error conventions:** returning a result, returning an error state, throwing an exception, timing out, or being canceled.

For instance, for the GCD algorithm, one can choose precondition \(a,b\in\mathbb N_0\) and \(a+b>0\), and postcondition that result \(g\) satisfies \(g=\gcd(a,b)\). Without specifying the input domain, cases such as negative numbers or the pair \((0,0)\) can cause implementations to disagree on outcomes.

### 1.1. Hoare Triples

The foundational notation of program logic is the **Hoare triple**:

\[
\{P\}\;C\;\{Q\}.
\]

Under the common **partial correctness** interpretation, this notation states:

> For every initial state satisfying \(P\), if execution of \(C\) terminates normally, then the final state satisfies \(Q\).

Example:

\[
\{x\geq0\}\quad y:=x+1\quad\{y>x\}.
\]

In a mathematical integer model, the assignment increments x by one and stores it in y, so the postcondition holds provided the operation completes per defined semantics. If implemented with a fixed-width integer type that can overflow, the proof must add assumptions or preconditions on value bounds.

**A Hoare triple for partial correctness does not by itself say whether the program halts.** To express total correctness, some texts use \(\models_{\mathrm{tot}}\{P\}C\{Q\}\), or write “Hoare triple together with a termination proof”. Notations may vary; the two meanings must be distinguished.

### 1.2. Valid Inputs Do Not Mean All Inputs

A specification may intentionally restrict the input domain. For a real square-root function, precondition \(x\geq0\) can be reasonable; for a function dividing by b, precondition \(b\ne0\) is necessary.

If an input does not satisfy \(P\), the triple \(\{P\}C\{Q\}\) **makes no commitment** about behavior on that input. In real systems, rejecting input, throwing exceptions, or returning error codes must be governed by an additional specification, not silently treated as already proven correct.

One must also distinguish a **precondition** from a caller promise: if a public API can be called with arbitrary data, the program must validate or handle unmet preconditions according to the API contract.

## 2. Three Concepts: Formal Statement and Comparison

Let \(S\) be the set of states, \(P,Q\subseteq S\). Suppose executing program \(C\) under chosen semantics produces state traces that may terminate normally, encounter an error, or run infinitely.

### 2.1. Partial Correctness

**Partial correctness** states:

\[
\forall s_0\in P,\quad
\text{if an execution of }C\text{ from }s_0
\text{ terminates normally at }s_f,
\text{ then }s_f\in Q.
\]

If the semantics permits multiple executions (such as thread schedules), the requirement applies to **all normally terminating executions** under consideration, not just one favorable path.

A program **can loop infinitely on every input** and still satisfy a partial-correctness Hoare triple, because no normal termination violates the postcondition. This is a logical property of implication, **not** evidence that the program is useful.

Example in pseudocode:

~~~text
WHILE true DO
    SKIP
END WHILE
~~~

In an ideal model where SKIP always executes and the condition is always true, the program never terminates. Thus the partial-correctness triple \(\{\mathrm{true}\}\ C\ \{\mathrm{false}\}\) can hold under **semantics considering only normal termination**: no final state exists to refute the postcondition. Clearly, however, the program is **not totally correct** under precondition true.

### 2.2. Termination

**Termination** of C under precondition P states:

\[
\forall s_0\in P,\quad
\text{every considered execution of }C\text{ is finite}.
\]

For deterministic programs, each input leads to at most one trace, so we only need to prove that trace is finite. For nondeterministic or concurrent programs, multiple traces may arise from one state: to guarantee termination in a strong sense, one must rule out **all infinite traces** permitted by the model, or explicitly state fairness assumptions where applicable.

**Finiteness does not automatically mean success.** A program might throw an exception after two instructions, be canceled, or return an error code. Hence when proving total correctness, one must specify whether the program must **terminate normally with a valid result**, or terminate in a specified set of outcomes including errors.

### 2.3. Total Correctness

In a sequential program model without unspecified abnormal errors, we have:

\[
\boxed{\text{Total correctness}
=\text{Partial correctness}+\text{Normal termination}.}
\]

For every initial state satisfying \(P\), the program must terminate normally and the final state must satisfy \(Q\).

| Question | Partial correctness | Termination | Total correctness |
| --- | --- | --- | --- |
| When halting, is the result right? | Yes, per postcondition | Unspecified | Yes |
| Does it complete on all valid inputs? | Not guaranteed | Yes, per stated termination kind | Yes |
| Can it hold even if looping infinitely? | Yes | No | No |
| Can it hold even if returning wrong result? | No, if returning wrong on valid input | Yes | No |
| What must be proven? | Preservation of properties and postcondition | Progress toward termination | Both parts |

### 2.4. Four Contrasting Scenarios

1. **Always halts, always right:** For \(n\geq0\), returns \(n(n+1)/2\) in an unbounded integer model. This is an example of a program that can be totally correct if the computation is implemented under appropriate semantics.
2. **Halts but wrong:** For \(n\geq0\), returns 0 for every n when asked for the sum from 1 to n. The function halts yet violates the postcondition when \(n>0\).
3. **Right if it halts, yet may not halt:** A loop searching for an element in a list returns only when found, with no exit branch when absent. Under a precondition not guaranteeing existence, partial correctness may hold while termination fails.
4. **Does not halt and can also return wrong:** A program has an infinite-loop path for some inputs and terminates with a wrong value on others. It satisfies neither requirement.

A program that **always halts** is not necessarily partially correct; a partially correct program does not necessarily halt. These are two independent axes of verification.

## 3. Execution Traces and Viewing a Program as a State Transition System

We can describe a program using a **configuration** \(c=(pc,\sigma)\), where \(pc\) is the control location and \(\sigma\) is the state of variables. The relation:

\[
c\longrightarrow c'
\]

denotes a single execution step. A trace is a sequence:

\[
c_0\to c_1\to\cdots\to c_k
\]

if it terminates after k steps, or:

\[
c_0\to c_1\to c_2\to\cdots
\]

if it extends infinitely.

In a loop example:

~~~python
def count_to_three() -> int:
    x = 0
    while x < 3:
        x += 1
    return x
~~~

The state at the **start of the loop** has x equal to \(0,1,2,3\) in turn. At x=3, the condition becomes false so the program terminates with result 3.

If we change the update to x -= 1, starting from x=0 we get the sequence \(0,-1,-2,\ldots\). The condition x<3 remains true, so in an unbounded mathematical integer model, the program does not halt. The claim “if it returns, the result equals 3” is not refuted because that execution never returns; yet the requirement to return 3 for all inputs is violated regarding **termination**.

### 3.1. Distinguishing Terminating States from Stuck States

Not every state **with no next step** is a successful termination. A program can get stuck due to an undefined instruction, invalid memory access, or a type error.

When modeling, one should separate:
- \(F\): normal terminating states.
- \(E\): modeled error states.
- Infinite traces: non-terminating executions.
- Stuck states outside \(F\cup E\): the model or program may be missing rules.

One must determine whether the postcondition applies to **F**, or additionally describes cases in E. If a program “terminates” via an unexpected exception, that must not be treated as a total-correctness proof merely because the trace is finite.

### 3.2. Environments with Multiple Schedules

If two threads act on shared memory, different traces may exist from the same input. Then, a total-correctness proof meaning “every trace completes and satisfies Q” must consider **all permitted schedules**. If one only says “it will eventually be scheduled”, one must state a **fairness** assumption explicitly; otherwise, a thread can suffer infinite starvation in the model.

For long-running services such as network servers, the entire program is often **designed not to terminate**. Requiring total correctness of “the entire server” in the sense of halting would be inappropriate. Instead, one can specify correctness of **individual requests**, safety of states, and progress/responsiveness under clear environmental assumptions.

## 4. Proof Toolkit: Hoare Axioms and Rules

Hoare logic lets us decompose correctness reasoning along program structure. The basic rules below apply to an idealized imperative language where assignments and expressions cause no out-of-model errors.

### 4.1. Assignment and Substitution

Assignment rule:

\[
\{Q[x\leftarrow E]\}\ x:=E\ \{Q\}.
\]

\(Q[x\leftarrow E]\) means replacing **every free occurrence** of variable x in Q with expression E, with capture-avoiding substitution if quantifiers are used. We prove what must hold *before* the assignment by working backward from the postcondition.

For example, suppose we want to prove that after **x := x + 1**, x>0 holds. Substituting x+1 for x in x>0 gives precondition x+1>0, equivalent to x>-1 over integers. Thus:

\[
\{x>-1\}\ x:=x+1\ \{x>0\}.
\]

The x on the right-hand side of assignment is the value **before** the execution step; the x in the postcondition is the value **after** the step.

### 4.2. Skip, Sequential Composition, and Branching

**Skip:**

\[
\{P\}\ skip\ \{P\}.
\]

**Sequence:** If \(\{P\}C_1\{R\}\) and \(\{R\}C_2\{Q\}\), then:

\[
\{P\}\ C_1;C_2\ \{Q\}.
\]

**Branching:** For **if B then C1 else C2**, to obtain postcondition Q, we need:

\[
\{P\land B\}C_1\{Q\}
\quad\text{and}\quad
\{P\land\neg B\}C_2\{Q\}.
\]

Proving only one branch is insufficient; both then and else branches must be covered if the precondition allows them to occur.

### 4.3. Consequence Rule

If \(P\Rightarrow P'\), we already know \(\{P'\}C\{Q'\}\), and \(Q'\Rightarrow Q\), then we deduce:

\[
\{P\}\ C\ \{Q\}.
\]

We can **strengthen the precondition** or **weaken the postcondition** of a valid triple. One must not reverse the direction of implications. For instance, knowing a program works for x>0 is not enough to claim it works for all x≥0; yet if proven for all x≥0, one can conclude it works on the narrower domain x>0.

### 4.4. Invariants and the While Rule

Consider a loop of the form **while B do C**. Choose a proposition \(I\), called a **loop invariant**, such that:

\[
\{I\land B\}\ C\ \{I\}.
\]

Then the rule deduces partial correctness:

\[
\{I\}\ \text{while }B\text{ do }C\ \{I\land\neg B\}.
\]

To apply this to specification \(\{P\}\ \text{while }B\text{ do }C\ \{Q\}\), we additionally need \(P\Rightarrow I\) and \((I\land\neg B)\Rightarrow Q\).

An invariant is something that holds **at the loop check point** (usually the start of each iteration), not necessarily at every statement inside the loop body. Proving an invariant has three parts:

1. **Initialization:** \(P\Rightarrow I\).
2. **Maintenance:** Each iteration starting with \(I\land B\) ends with I.
3. **Upon exit:** \(I\land\neg B\Rightarrow Q\).

These three parts guarantee only that **if the loop exits**, then Q holds. They do not guarantee that condition B eventually becomes false. Termination requires a separate argument.

## 5. Complete Example: Proving a Program Computing the Sum from 1 to n

Consider the problem of computing:

\[
S(n)=1+2+\cdots+n=\frac{n(n+1)}2,\qquad n\in\mathbb N_0.
\]

Goal: for every integer \(n\geq0\), the program **terminates normally** and returns \(S(n)\) accurately.

~~~python
def sum_first_n(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    i = 0
    total = 0

    while i < n:
        i = i + 1
        total = total + i

    return total


assert sum_first_n(0) == 0
assert sum_first_n(1) == 1
assert sum_first_n(4) == 10
~~~

Let us analyze the loop along two independent objectives.

### 5.1. Partial Correctness: Constructing the Invariant

Right before each check of **i < n**, choose:

\[
I:\quad 0\leq i\leq n
\quad\land\quad
total=\sum_{k=1}^{i}k=\frac{i(i+1)}2.
\]

**Base case:** After the two assignments, \(i=0\), \(total=0\). With \(n\geq0\), we have \(0\leq i\leq n\) and the empty sum equals 0. The invariant holds.

**Maintenance:** Suppose I holds and i<n holds. The loop assigns:

\[
i'=i+1,\qquad total'=total+i'.
\]

Since i<n, it follows that \(i'\leq n\), and also \(i'\geq1\). From the formula in I:

\[
\begin{aligned}
total'
 &=\frac{i(i+1)}2+(i+1)\\
 &=\frac{(i+1)(i+2)}2\\
 &=\frac{i'(i'+1)}2.
\end{aligned}
\]

Thus I holds at the start of the next iteration.

**Upon exit:** Condition i<n is false, i.e., i≥n. Combined with invariant i≤n, we get i=n. From the formula for total in I:

\[
total=\frac{n(n+1)}2=S(n).
\]

We have proven: **if the loop terminates normally, the result is right**. That is partial correctness.

### 5.2. Termination: Variant Function

At the start of each iteration, define:

\[
V=n-i.
\]

By the invariant, V is a non-negative integer. When the loop body executes, condition i<n gives \(V>0\). After one iteration:

\[
V'=n-(i+1)=V-1.
\]

V decreases strictly and cannot decrease infinitely within the non-negative integers. Hence condition i<n eventually becomes false and the loop halts.

**Total correctness conclusion:** For \(n\geq0\) and integer addition with non-overflowing mathematical semantics, the program terminates and returns \(n(n+1)/2\). Conceptually:

\[
\{n\in\mathbb N_0\}\quad
sum\_first\_n(n)\quad
\{\text{result}=n(n+1)/2\},
\]

accompanied by the **termination proof** above.

### 5.3. Complexity Analysis After Proof

For n≥0, the loop runs exactly n iterations. Each iteration has a fixed number of assignments and arithmetic operations, so in the unit-cost model:

- Time \(T(n)=\Theta(n+1)\); commonly stated as \(O(n)\) for large n and n≥1.
- Auxiliary memory \(O(1)\) **integer cells** (i, total).

Considering bit length of arbitrary-precision integers, total may need \(\Theta(\log(n+1))\) bits for sufficiently large n, and addition cost is no longer constant in the bit model. Using 32-bit or 64-bit fixed integers, the sum may overflow for large n; then a proof over mathematical integers is insufficient for the fixed-machine-type program.

**Correctness and complexity answer two different questions:** Invariants and decreasing functions prove *rightness and halting*; counting iterations and per-iteration cost proves *how long it runs*.

## 6. How to Prove a Loop Terminates

To prove halting, one usually finds a quantity showing how far the program remains from its stopping point. This quantity is called a **loop variant** or **ranking function**.

### 6.1. Conditions for an Integer Variant Function

For loop **while B do C**, a function \(V(s)\) on states must satisfy:

1. **Bounded below:** Whenever the loop is still allowed to continue, V takes values in \(\mathbb N_0\) or another well-ordered set.
2. **Strictly decreasing:** Upon completing each full iteration, from a state satisfying the invariant and B to the next check, \(V(s')<V(s)\).
3. **Not broken by the loop body:** Executing the steps of one iteration is well-defined and completes in the chosen model; if the body itself could run forever, body termination must be proven.

There cannot be an infinite strictly decreasing sequence of non-negative integers. That is the mathematical foundation of termination proofs.

### 6.2. Decreasing Alone Is Insufficient Without a Lower Bound

Consider:

~~~text
x <- 0
WHILE true DO
    x <- x - 1
END WHILE
~~~

The expression \(V=x\) decreases after each iteration: 0, -1, -2, -3, ... Yet it is **not bounded below** in the integers, so termination cannot be inferred. Conversely, the loop:

~~~text
x <- 0
WHILE x < 10 DO
    x <- x + 1
END WHILE
~~~

has \(V=10-x\), which is a non-negative integer while looping and decreases by 1 per iteration, so it terminates.

A variable **increasing steadily** does not automatically prove halting; there must be a **finite bound** and the stopping condition must align with that bound.

### 6.3. Multiple Nested Indices: Lexicographic Order

Some algorithms do not have a single simple counter that always decreases. Suppose n,m are non-negative integers and a program traverses a grid of n rows, m cells each:

~~~python
def visit_grid(n: int, m: int) -> int:
    if n < 0 or m < 0:
        raise ValueError("dimensions must be non-negative")

    i = 0
    j = 0
    visited = 0

    while i < n:
        if j < m:
            visited += 1
            j += 1
        else:
            i += 1
            j = 0

    return visited


assert visit_grid(2, 3) == 6
assert visit_grid(3, 0) == 0
~~~

At the start of the loop we always have \(0\leq i\leq n\) and \(0\leq j\leq m\). When i<n, choose the pair:

\[
V(i,j)=(n-i,\ m-j)
\]

with lexicographic order on \(\mathbb N_0\times\mathbb N_0\).

- If j<m, the first component stays unchanged while the second decreases by 1.
- If j=m, i increments by 1 and j resets to 0. The first component decreases by 1; even though the second increases back to m, **the pair still decreases lexicographically**.

Lexicographic order on a finite product of well-ordered sets still has no infinite descending chains. Hence the loop halts. A single integer function can also be used here:

\[
R=(n-i)(m+1)+(m-j).
\]

In each body step, R decreases by exactly 1 when i<n. Both approaches provide termination evidence, provided all values and updates used in the proof match the code.

### 6.4. A Decreasing Quantity Need Not Be a Program Variable

A recursive algorithm can decrease in data size, a tree algorithm in remaining height, a search algorithm in candidate count. The decreasing quantity only needs to be **computable from the state**, not necessarily declared or updated directly in code.

For example, binary search can choose \(V=hi-lo\), the number of remaining candidate positions. Each step shrinks the interval; unless V is proven to decrease in **both branches**, the algorithm risks infinite looping.

## 7. Second Example: Euclid's Algorithm and Recursion

Euclid's algorithm finds the greatest common divisor using the property:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\quad\text{when }b>0.
\]

Consider domain \(a,b\in\mathbb N_0\), \(a+b>0\). Loop version:

~~~python
def gcd_euclid(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("a,b must be non-negative and not both 0")

    while b != 0:
        a, b = b, a % b

    return a


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(0, 7) == 7
assert gcd_euclid(9, 0) == 9
~~~

### 7.1. Invariant to Prove Partial Correctness

Let \(a_0,b_0\) be the initial inputs. Choose:

\[
I:\quad
a,b\in\mathbb N_0,\quad a+b>0,
\quad \gcd(a,b)=\gcd(a_0,b_0).
\]

**Initialization:** Clearly holds at \((a_0,b_0)\).

**Maintenance:** If b>0, the new pair is \((b,r)\) with \(r=a\bmod b\), \(0\leq r<b\). The pairs a,b and b,r share the same set of common divisors, hence the same GCD. The new pair has first element b>0, so the sum stays positive.

**Upon exit:** b=0 and a>0. We have:

\[
a=\gcd(a,0)=\gcd(a_0,b_0).
\]

If it halts, the returned result is right.

### 7.2. Decreasing Quantity to Prove Termination

When b>0, choose \(V=b\). After the transition step, b' = a%b, satisfying:

\[
0\leq b'<b.
\]

V is a non-negative integer and decreases strictly after each iteration. Thus the algorithm halts on all valid inputs. Combined with the invariant, Euclid's algorithm is **totally correct** on the stated domain.

### 7.3. Converting to Recursion

The same rule can be written as:

~~~python
def gcd_recursive(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("a,b must be non-negative and not both 0")
    if b == 0:
        return a
    return gcd_recursive(b, a % b)


assert gcd_recursive(48, 18) == 6
~~~

The recursion proof uses **strong induction** or well-ordering on b: if b=0, returning a gives the GCD; if b>0, the recursive call passes b'=a%b<b, so the inductive hypothesis guarantees the sub-call terminates with \(\gcd(b,a\bmod b)=\gcd(a,b)\).

**Implementation limit note:** The recursive version uses the call stack; on systems with call-depth limits, one must consider input domain and resources. A termination proof in a mathematical model does not guarantee an implementation will not exhaust stack, run out of RAM, or be killed by the environment.

## 8. Binary Search: Right Output Yet Must Also Shrink the Interval

Problem: given array A of n elements sorted in non-decreasing order, find the **first index** i where \(A[i]\geq x\), or n if absent. A loop version:

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([2, 4, 4, 7], 4) == 1
assert lower_bound([2, 4, 4, 7], 9) == 4
assert lower_bound([], 3) == 0
~~~

Preconditions include the array sorted non-decreasingly and a consistent comparison relation. Invariant at the start of each iteration:

\[
0\leq lo\leq hi\leq n;
\quad
\forall j<lo,\ A[j]<x;
\quad
\forall j\geq hi,\ j<n\Rightarrow A[j]\geq x.
\]

When \(A[mid]<x\), all elements from lo to mid are smaller than x due to ordering, so lo can become mid+1. When \(A[mid]\geq x\), all elements from mid onward meet the threshold, so hi can become mid. The invariant is preserved. When lo=hi, the lower-bound postcondition is satisfied.

**Decreasing quantity:** \(V=hi-lo\). When lo<hi, mid lies in \([lo,hi)\). Updating lo=mid+1 strictly increases lo; setting hi=mid strictly decreases hi. Hence V decreases in both branches and stays non-negative: the loop halts.

### 8.1. A Small Change That Breaks Termination

If we change the first branch to:

~~~python
# Bug: may fail to advance lo.
if a[mid] < x:
    lo = mid
else:
    hi = mid
~~~

with A=[2], x=3, we get lo=0, hi=1, mid=0, A[mid]<3. After the update step, lo stays 0 and hi stays 1. The state repeats infinitely. This is a bug of **failing to decrease the variant function**, not a postcondition bug occurring after termination.

This is also why “the algorithm is called binary search” is not enough to prove halting: one must inspect **exact boundary updates in the code under review**.

## 9. Cases Where a Program Halts Yet Is Not Totally Correct

In real programming languages, “halting” has multiple meanings. A statement can return normally, throw an exception, crash the program, be terminated by the OS, or lose connection to another service. When proving total correctness, one must decide **which cases count as specification-compliant termination**.

### 9.1. Normal Termination and Exceptions

Consider the program:

~~~python
def reciprocal(x: float) -> float:
    return 1.0 / x
~~~

With x=0.0, Python raises **ZeroDivisionError**, returning no value. If the precondition is x≠0 and input is an appropriate finite floating-point number, we can analyze results on that domain. If the specification says “for every real number x, the function returns a real number 1/x”, the requirement is **not satisfied** because at x=0, 1/x is undefined.

An API can choose a more general specification: for x≠0 return the result, for x=0 return a structured error code. Then, the **postcondition** must describe both branches. This turns “terminating with an expected error” into a valid outcome under the API contract, rather than blindly calling every exception correct.

Conceptual example:

~~~text
INPUT: finite real number x

IF x == 0:
    RETURN Error("DIVISION_BY_ZERO")
ELSE:
    RETURN Ok(1 / x)
~~~

To prove total correctness, we must ensure both branches halt, return the right result variant for x, and division follows the chosen semantics. With floating-point numbers, the result is an **approximation** under machine arithmetic standards, not exact mathematical real division; the postcondition must reflect this if required by the application.

### 9.2. Overflow and Data Type Differences

Consider the loop summing from 1 to n. The proof used the identity:

\[
total+i'= \frac{i(i+1)}2+(i+1).
\]

In mathematical integers, addition never overflows. Yet with a bounded 32-bit integer counter, the sum can exceed the representable range. If overflow wraps or alters the value, the mathematical invariant can break; if the language defines signed integer overflow as undefined behavior in certain contexts, there may not even be a well-defined transition to reason about.

This can be handled by:

- **Restricting the precondition:** Accept only n such that intermediate values and results stay within representable bounds.
- **Using a wider type:** Still requires checking the maximum valid value.
- **Using arbitrary-precision integers:** Changes memory and operation cost models.
- **Detecting overflow:** Returning a controlled error instead of continuing with a wrong value.

The mathematical proof is not wrong; it simply applies in **a different model** from an execution model with overflow. What must be fixed is the alignment between specification and program.

### 9.3. Program Halted Yet Postcondition Is Wrong

A loop can halt thanks to a counter while updating the sum wrongly:

~~~python
def wrong_sum(n: int) -> int:
    total = 0
    i = 0
    while i < n:
        i += 1
        total += i - 1  # Wrong: sums from 0 to n-1.
    return total


assert wrong_sum(4) == 6  # Requirement to compute 1+2+3+4 is 10.
~~~

For n≥0, the loop still ends after n iterations, so it has termination. Yet for n>1, the result differs from the required sum. In an exception-free model, the program **fails partial correctness** against the given postcondition because a normally terminating execution exists that returns a wrong answer.

Termination can be proven using the same decreasing function as a right program. **A decreasing function does not prove the result is right**; it proves only progress toward termination.

## 10. Nondeterministic, Concurrent Programs and Fairness Assumptions

For deterministic sequential programs, each initial state usually leads to one execution trace. In systems with multiple threads, schedulers, I/O, and external events, **multiple traces** can arise from the same state.

### 10.1. Halting on One Trace Is Not Enough

Suppose a system has state START and two choices:

~~~text
                  -> DONE
START -> CHOOSE --
                  -> CHOOSE
~~~

If CHOOSE can transition back to CHOOSE forever, the system has a trace halting at DONE and an infinite trace looping at CHOOSE. When requiring “every execution terminates”, the system **fails termination**, even though one successful trace exists.

In testing, observing one trace reaching DONE does not prove termination across all schedules. One must specify quantifiers clearly:

- **May terminate:** there exists a terminating trace.
- **Must terminate:** every considered trace terminates.

Total correctness in the strong sense usually requires **must terminate**, not merely may terminate.

### 10.2. Fairness Must Not Be Assumed Implicitly

Consider two tasks A and B ready to run. If the scheduler always picks A and ignores B, B may never finish even though every step of B is valid and given enough steps it would halt.

A proof that “B eventually completes” may require assuming:

> If an action of B is continuously enabled, the scheduler will eventually select that action.

This is a form of **weak fairness**; stronger or different fairness definitions depend on the model. One must specify the kind of fairness and prove the execution system satisfies it, rather than treating “fair” as an unconditional guarantee.

A system can always **guarantee safety** yet fail to guarantee **liveness**: no bad state is reached, yet some task never finishes. This connects partial correctness/termination to the distinction between **safety** and **liveness** in distributed systems.

### 10.3. Deadlock and Livelock

**Deadlock** is a situation where components wait on each other in a way that prevents them from making progress. **Livelock** is a situation where the system continually takes transition steps without progressing toward its goal. Both can defeat the requirement that “a transaction eventually completes”.

Example of two threads holding two locks in opposite orders:

~~~text
Thread A: holds lock X, waits for lock Y
Thread B: holds lock Y, waits for lock X
~~~

If the model allows both threads to reach the state above with no action releasing a lock, the system deadlocks. A total-correctness proof for the transaction under all schedules must exclude or handle such states.

However, **a system waiting for new work is not necessarily deadlocked**. A server in an IDLE state is usually valid. The specification must clarify what “progress” means for the type of program under consideration.

### 10.4. Timeouts and Already-Executed Transactions

Suppose an application sends a money-transfer request and waits for a response. After 5 seconds, the application times out and returns an error. Can we conclude the bank transaction never happened? **No.** The request may have been processed while the response was lost.

Thus, “the network call halted due to timeout” does not ensure transaction correctness under a postcondition of “transfer money only when success is received”. Practical designs require modeling an **undetermined outcome** state, unique transaction IDs, reconciliation mechanisms, and appropriate idempotency.

Proving total correctness for distributed tasks requires stating environmental assumptions: can the network drop packets infinitely, does the server always respond, how many retries are allowed, and what is guaranteed on failure.

## 11. Weakest Preconditions and Backward Reasoning

Sometimes we know the **postcondition Q** in advance and want to deduce **which precondition suffices for the program to achieve Q**. This approach involves **weakest precondition (wp)** and **weakest liberal precondition (wlp)**.

### 11.1. Two Operators with Different Meanings

For program C and postcondition Q:

- **wlp(C,Q):** The set of initial states such that **every normally terminating execution** satisfies Q. It aligns with partial correctness; non-terminating traces do not refute wlp.
- **wp(C,Q):** The set of initial states guaranteeing **termination per required semantics** and that Q holds. It aligns with total correctness.

In common models without abnormal errors:

\[
wp(C,Q)\Rightarrow wlp(C,Q).
\]

Because wp additionally requires halting, the set of states satisfying wp is usually a **subset** of states satisfying wlp.

Example with **while true do skip**:

- wlp(C,Q) can be true, because no normally terminating execution makes Q false.
- wp(C,Q) is false, because no initial state makes that loop terminate.

This makes clear by formula why partial correctness **does not equate to** total correctness.

### 11.2. Computing the Weakest Precondition for Assignment

Suppose postcondition x≥10 is required after the statement:

~~~text
x <- 2 * x + 1
~~~

We substitute the right-hand side expression into Q:

\[
2x+1\geq10
\iff
x\geq4.5.
\]

If x is an integer, the equivalent precondition is \(x\geq5\). In a model where assignment always terminates and never overflows, this is the weakest precondition ensuring the postcondition. If x is a fixed-width integer that can overflow, the formula must add machine-type range constraints.

### 11.3. Sequential Statements: Working Right to Left

Given program:

~~~text
x <- x + 2
x <- 3 * x
~~~

Postcondition x≥15 is needed. Starting from the second statement:

\[
wp(x:=3x,\ x\geq15)\equiv x\geq5.
\]

Then stepping back through the first statement:

\[
wp(x:=x+2,\ x\geq5)\equiv x\geq3.
\]

Thus under non-overflowing arithmetic and always-terminating assignments, precondition x≥3 ensures final result x≥15. This is a direct application of the assignment and sequence rules.

### 11.4. With Loops, Difficulty Lies in Invariants and Termination

For general while loops, wp cannot always be computed by a few simple substitutions. One must typically find an **invariant** to prove the postcondition and a **decreasing function** to prove termination. Finding invariants or decreasing functions for arbitrary programs can be hard, and no general algorithm always solves it for every program.

Backward reasoning helps design preconditions and verify individual statements, yet does not replace understanding loop structure and language semantics.

## 12. Theoretical Limit: The Halting Problem

The question “does a program terminate?” seems simple, yet in general computation models it has a fundamental limit: **no general algorithm exists that always correctly decides termination of every program on every input**.

This is the content of the **halting problem**. We can sketch the proof by contradiction: suppose a decider H(P,x) always tells whether program P halts on input x. Use H to construct program D which, given its own code, **runs forever if H predicts it halts**, and **halts if H predicts it does not halt**. Running D on D's own code leads to a contradiction. Hence such a general H cannot exist.

This **does not mean** termination cannot be proven in practice. Many loops, recursions, and algorithms have simple decreasing functions allowing rigorous proofs. Automated verification tools can also decide **restricted classes of programs** or find proofs for many concrete programs, though they cannot both always halt and decide all general cases rightly.

One must distinguish:

- **Unprovable by current tool:** May be due to missing invariants or tool limitations.
- **Unknown whether program halts:** Insufficient evidence.
- **Proven non-terminating:** Evidence of a permitted infinite trace or perpetual cycle.
- **Halting problem undecidable in general:** Mathematical limit over all programs, not a conclusion about one specific function.

### 12.1. A Non-Terminating Loop Can Be Proven Non-Terminating

Consider:

~~~text
x <- 0
WHILE x >= 0 DO
    x <- x + 1
END WHILE
~~~

In the **unbounded mathematical integer model**, x stays non-negative and increments by 1; the condition is always true, so the loop is infinite. In a language with finite integer types, overflow behavior may differ or be undefined; one must not blindly apply proofs over \(\mathbb Z\).

We can prove a specific program non-terminating, even though no general algorithm always answers rightly for every program.

## 13. Testing, Verification, and Scope of Conclusions

**Testing** runs the program on a finite set of inputs. It is very useful for finding bugs and confirming concrete behavior, yet by itself does not prove total correctness over an infinite input domain.

**Proof** reasons from specifications, semantics, and axioms to establish a property for all inputs within assumed bounds. A proof can be more rigorous than testing, yet if the specification is wrong or the model omits hardware errors, concurrent data mutation, integer overflow, and library behavior, the conclusion may not apply to the real implementation.

### 13.1. Contract-Based Testing

One can write a reference program to check the results of the summation algorithm:

~~~python
def reference_sum(n: int) -> int:
    return n * (n + 1) // 2


for n in range(0, 1000):
    assert sum_first_n(n) == reference_sum(n)
~~~

Testing on 1,000 inputs increases confidence, yet is not a proof for all n. A bug appearing only at very large n or upon overflow will go undetected by this suite.

One must also test out-of-domain inputs, such as n<0, according to the chosen contract. For sum_first_n in Section 5, the policy is raising ValueError rather than returning a sum.

### 13.2. Assert Is Not Automatically a Proof

An **assert** statement checks a condition at runtime. It can catch a broken invariant in an observed case, yet cannot guarantee the invariant holds across **all** reachable states just because checks did not fail in a few runs.

Asserts can support development, for example:

~~~python
def sum_with_checks(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    i = 0
    total = 0

    while i < n:
        assert 0 <= i <= n
        assert total == i * (i + 1) // 2
        i += 1
        total += i

    assert total == n * (n + 1) // 2
    return total
~~~

These checks reflect propositions in the proof yet only matter when executed. In Python, assert can be disabled under certain optimization modes, so do not use assert for security checks or mandatory application input validation.

### 13.3. Three Levels of Evidence Commonly Combined

| Approach | Contribution | Limitation |
| --- | --- | --- |
| Hand calculation and trace tables | Clarifies algorithm, finds boundary bugs | Covers only a few cases |
| Automated property-based testing | Explores many inputs, reduces regressions | Does not cover all states by default |
| Invariant + variant proof | General evidence under model and preconditions | Depends on accuracy of model, assumptions, and proof |
| Finite-state model checking | Explores all states in defined finite model | State explosion possible; model may be incomplete |
| Static analysis / formal verification | Checks constraints and finds counterexamples automatically | May be inconclusive or require annotations |

The best evidence usually combines **clear specifications, algorithmic-level proofs, and implementation testing**, rather than relying on a single method as absolute.

## 14. Connections to Real Systems

In foundational algorithms, termination is usually studied for loops and recursion. When moving to real software, outcomes also depend on the operating system, network, databases, and external components. One must separate **what the algorithm controls** from **environmental assumptions**.

### 14.1. Reading from a File: End of File or Infinite Wait?

A program reading from a finite file can halt upon reaching EOF if every read advances and no unhandled error arises. Meanwhile, a program reading continuously from a socket might wait indefinitely for input:

~~~text
OPEN CONNECTION
WHILE no end message DO
    RECEIVE NEXT MESSAGE
    PROCESS MESSAGE
END WHILE
~~~

One cannot prove this loop terminates without a **guarantee** that the end message will arrive. Worse, a RECEIVE call may block indefinitely if there is no timeout and the channel does not close.

To establish a terminating contract for a single operation, one can specify:

- Limits on message size and read count.
- Timeout for waiting operations, along with the meaning of a timeout result.
- Cancellation or connection-close mechanism when conditions are unmet.
- Runtime or API guarantees on whether the wait truly returns upon timeout.

However, a timeout only ensures a **caller-side termination mechanism** under stated conditions; it does not prove the remote side has not performed the task. For distributed protocols, call termination and task correctness must be specified separately.

### 14.2. Database Transactions: Completion and Preserving Invariants

Suppose a business operation transfers a positive amount \(d\) between two accounts, with precondition that source balance is at least d. A business invariant might be:

\[
balance_A+balance_B = \text{constant}
\]

in states observed after transaction completion, if the model excludes fees or external money sources.

If the program updates A and fails before updating B, the sum changes and violates the invariant. **Atomic transactions** are designed so related changes are either committed together or rolled back per DB semantics.

One must distinguish:

- **Partial correctness:** If the transaction commits successfully, final balances must match preconditions and transfer rules.
- **Termination:** Under what conditions is a transaction request guaranteed to return an outcome, given possible lock waits and database disconnections?
- **Total correctness under application contract:** Given stated resource and environmental assumptions, each request eventually returns an allowed outcome such as Success or a defined Error, and all durable changes satisfy invariants.

A transaction returning an error can be a **valid** outcome if the contract permits it, yet does not mean the transfer “succeeded”. Status naming and postconditions must be clear to avoid confusion.

### 14.3. Multithreading: Each Thread Halting Does Not Ensure System Progress

In concurrent systems, two individual operations can each be finite yet wait on each other infinitely via locks or queues. For example, A waits for B's signal, and B waits for A's signal. If both are waiting and no other actor signals, no progress occurs.

Proving “each loop body contains finitely many instructions” does not suffice to prove two threads complete. One must specify schedules, resource dependencies, wait timeouts, wakeup conditions, and cancellation mechanisms.

### 14.4. Optimizations Can Alter Proofs

An algorithm may be optimized by swapping data structures, removing checks, caching, or parallelizing. If changes only improve time while preserving preconditions, postconditions, and observable semantics, the program still meets the specification. Yet one must not assume every optimization preserves correctness.

For instance, parallelizing a floating-point summation loop can alter the **addition order**. Floating-point addition is not strictly associative like mathematical real addition, so bit-level results may differ. If the postcondition demands bit-exact results, different summation strategies may not be equivalent. An error-tolerance specification may be more appropriate depending on the problem.

## 15. Practical Workflow for Proving Total Correctness

When facing a new problem, follow a checkable sequence:

1. **State the input set.** Specify types, domains, sortedness, and whether data can change concurrently.
2. **State the postcondition.** Describe right outputs and memory, data, or object invariants. Separate success outcomes from policy-defined error outcomes.
3. **Choose execution semantics.** What constitutes one step? Can integers overflow? Can reads block? How many schedules exist?
4. **Identify loops or recursion.** Locate where invariants and decreasing arguments are needed.
5. **Find the invariant.** It must hold initially, be preserved by each iteration, and be strong enough to imply the postcondition upon exit.
6. **Prove partial correctness.** Write out initialization, maintenance, and conclusion separately, rather than only testing a few numbers.
7. **Find a decreasing function.** Choose remaining work, input size, lexicographic pairs, or a measure over a well-ordered set.
8. **Prove termination.** Show the measure stays in a lower-bounded domain and strictly decreases along **every** continuing branch; check that body steps and sub-calls complete.
9. **Handle error states and environment.** If exceptions, timeouts, overflows, or cancellations occur, extend the postcondition or narrow the input domain per contract.
10. **Combine both results.** Conclude total correctness **only** when both result correctness and termination are proven under the same set of assumptions.
11. **Inspect the implementation.** Use boundary cases, automated tests, numeric type analysis, large data, concurrent schedules, and re-read condition structures.
12. **Document conclusion limits.** E.g., “correct on mathematical integers”, “correct for n≤N to avoid overflow”, or “responds within deadline if external service responds as assumed”.

### 15.1. Short Proof Report Template

~~~text
Problem:
    Description of desired outcome.

Precondition P:
    Conditions on inputs, memory, and environment.

Postcondition Q:
    Properties that must hold upon valid termination.

Loop invariant I:
    Proposition maintained at the loop check point.

Proof of I:
    (1) P => I at start.
    (2) I and loop condition => I still holds after body.
    (3) I and negated loop condition => Q.

Variant function V:
    A state value belonging to a well-ordered set.

Termination proof:
    (1) V is valid/bounded below while loop runs.
    (2) V strictly decreases after every iteration.
    (3) Loop body and related operations complete.

Conclusion:
    Partial correctness: ...
    Termination: ...
    Total correctness: ... on domain P and stated assumptions.

Implementation risks:
    Overflow, exceptions, memory, concurrency, I/O, timeouts...
~~~

## 16. Common Misconceptions

| Wrong or incomplete claim | Problem | Sound reasoning |
| --- | --- | --- |
| “Testing many runs works, so program is totally correct” | Does not cover all inputs/schedules | Combine testing with general proof |
| “Hoare triples always guarantee halting” | Partial notation does not imply termination | Add decreasing function or total rule |
| “If a program does not halt, postcondition is violated” | Under partial correctness, postcondition applies only to normal termination | Separate partial and total meanings |
| “Having an invariant means the loop halts” | Invariant can hold forever in an infinite loop | Must prove decreasing function |
| “Variable decreasing each iteration is enough” | May decrease forever through negative integers | Specify well-ordered/lower-bounded domain |
| “One branch decreasing the measure is enough” | Another branch may loop forever | Prove across all permitted transitions |
| “Throwing an exception means proper completion” | Exception may lie outside postcondition | Clearly define valid results and error policy |
| “Always halting means always right” | Halting program can return wrong answer | Verify postcondition using invariant |
| “Seeing one halting trace means all traces halt” | Nondeterministic systems can have infinite traces | Distinguish may/must terminate |
| “Timeout means transaction definitely failed” | Server-side outcome may be unknown | Design idempotency, reconciliation, and undetermined states |
| “Proof on mathematical integers applies directly to machine int” | Overflow and numeric formats can change semantics | Add type and range constraints |
| “No algorithm solves the halting problem, so no loop can be proven” | Confuses general undecidability with concrete cases | Use induction, invariants, and variants for structured problems |

## 17. Practice Exercises and Solution Guides

### Exercise 1 — Distinguishing Three Properties

Consider three pseudocode functions on input \(n\in\mathbb N_0\), with postcondition “return \(n+1\)”:

~~~text
A: RETURN n + 1

B: RETURN n + 2

C: WHILE true DO SKIP END WHILE
~~~

Determine for each function: is it partially correct, does it terminate, and is it totally correct?

**Solution guide:**

- **A:** Partially correct, terminates, and totally correct under non-overflowing addition.
- **B:** Terminates yet fails postcondition, so neither partially nor totally correct.
- **C:** Does not terminate. Under partial-correctness semantics examining only normal terminations, C satisfies the condition vacuously because no final state exists; yet it is not totally correct.

Note that one must not conclude C “solves the problem”; it returns no result.

### Exercise 2 — Invariant for Multiplication by Repeated Addition

To compute \(a\cdot b\) for non-negative integers a,b:

~~~text
result <- 0
i <- 0
WHILE i < b DO
    result <- result + a
    i <- i + 1
END WHILE
RETURN result
~~~

Find the invariant, decreasing function, and postcondition.

**Hint:** Invariant \(0\leq i\leq b\) and \(result=a\,i\). Initialization holds as i=0, result=0. Each iteration increments i and adds a to result, preserving the relation. Upon exit i=b, returning \(a b\). Decreasing function \(V=b-i\) is non-negative and decreases by 1; the program is totally correct under non-overflowing integer arithmetic.

### Exercise 3 — Bug Due to Missing Termination

A binary search variant assigns **lo=mid** when \(A[mid]<x\) and **hi=mid** in the other branch. Find an input causing it to loop forever and explain using a variant function.

**Answer:** A=[2], x=3. Initially lo=0, hi=1, mid=0; since 2<3, lo remains 0. \(V=hi-lo=1\) does not decrease, and the state repeats infinitely. One must assign **lo=mid+1** in this branch.

### Exercise 4 — Proving Euclid

For inputs a=1071, b=462, list the pairs \((a,b)\) of Euclid's algorithm and explain the two independent proofs.

**Answer:**

\[
(1071,462)\to(462,147)\to(147,21)\to(21,0).
\]

**Partial correctness:** \(\gcd(a,b)\) is preserved by \((a,b)\to(b,a\bmod b)\). **Termination:** positive b decreases to a non-negative remainder smaller than b. Final result is 21.

### Exercise 5 — Non-Termination Despite a Variable Always Decreasing

Consider:

~~~text
x <- 0
WHILE true DO
    x <- x - 2
END WHILE
~~~

Why is x not a variant function proving termination?

**Answer:** x decreases strictly yet takes values 0,-2,-4,... and is not bounded below. The loop condition is always true; the program does not halt in the unbounded integer model.

### Exercise 6 — Writing a Contract for Division

Design a function dividing two integers a,b, returning **Ok(q)** if b is nonzero and division under chosen arithmetic policy is defined, or returning **Error(DIV_ZERO)** if b=0. State preconditions and postconditions to allow a total-correctness proof.

**Hint:** Choose whether division is **integer floor/truncating division**, **floating-point division**, or **rational division**. For integer division, specify rounding, precision, overflow, and edge-case errors. Preconditions can restrict a,b to safe representable ranges; postcondition is a two-case result type. Prove both branches are finite and return the right form per condition.

### Exercise 7 — Nondeterministic Scheduling

A task can finish in 3 CPU steps if run continuously. The scheduler might never pick it even though it stays READY. Can we conclude the task “always finishes” from the fact that it only takes 3 CPU steps?

**Answer:** No. One needs a scheduler progress assumption, such as a form of fairness ensuring a continuously ready task eventually runs enough times; otherwise, an infinite trace may exist where the task starves.

### Exercise 8 — Proving an Array Traversal Algorithm

Given a non-empty array A of n integers, program:

~~~python
def minimum(a: list[int]) -> int:
    if not a:
        raise ValueError("Non-empty array required")
    best = a[0]
    i = 1

    while i < len(a):
        if a[i] < best:
            best = a[i]
        i += 1

    return best
~~~

Identify the precondition, postcondition, invariant, and decreasing function.

**Suggested answer:**

- Precondition: n≥1, elements are comparable integers, array does not mutate during traversal.
- Postcondition: result equals \(\min\{A[0],\ldots,A[n-1]\}\).
- Invariant: \(1\leq i\leq n\) and **best is the minimum value of slice A[0:i]**.
- Initialization: i=1, best=A[0], so true.
- Maintenance: new element A[i] may be smaller than best, updating it; then i increments by 1, so best is the min of the longer prefix.
- Exit: i=n, best is the min of the entire array.
- Decreasing function: \(V=n-i\geq0\), decreases by 1 each iteration; loop halts.

This is a total-correctness proof for minimum search under mathematical integers and valid list access.

## 18. Summary

A program can be **right when it halts yet never halt**, or **always halt yet return wrong results**. Therefore:

\[
\boxed{\text{Total correctness}
=\text{Partial correctness}+\text{Valid termination}.}
\]

Hoare triples, invariants, and proof rules establish that **when a program completes, its result satisfies the specification**. Variant functions over a well-ordered set prove that loops or recursions **cannot continue forever**. Both parts must be proven under the same preconditions and execution model.

For real programs, additional work is checking numeric type limits, exception handling, resources, multithreading, I/O, and environmental assumptions. A proof valid on unbounded integers does not replace overflow testing; a network call timeout does not determine remote transaction state; one successful halting trace does not prove all schedules complete.

**Habit to build:** whenever writing a loop, recursion, or protocol, ask two separate questions: **“If it completes, why is the result right?”** and **“Why is completion guaranteed?”** Having grounded answers to both is the foundation for building reliable algorithms and computer systems.
