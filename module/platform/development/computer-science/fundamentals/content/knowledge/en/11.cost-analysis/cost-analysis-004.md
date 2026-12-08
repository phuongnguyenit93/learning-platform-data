# O, Omega, Theta Notation and Interpreting Asymptotic Bounds

One search algorithm may take 100 comparisons on a list, while another takes 10 comparisons. Is the second algorithm **always faster**? Not necessarily: how long is the list, does the data live in RAM or across a network, are comparisons equally expensive, and which cases do those two numbers represent? To answer systematically, computer science uses **algorithm cost analysis** and **asymptotic bounds**: \(O\), \(\Omega\), and \(\Theta\).

These notations are not real-time stopwatches; they describe **how a cost function grows as input size increases**. When understood properly, we can compare algorithms relatively independently of the machine, spot bottlenecks, and pick appropriate data structures. When misunderstood, it is easy to mistake "\(O(n)\)" for "runs in exact \(n\) steps", or assume Big-O always means worst case.

This lesson focuses on four competencies: **defining the cost function**, **reading and proving bounds**, **distinguishing upper – lower – tight bounds**, and **placing asymptotic results in the context of real computer systems**.

## 1. What Cost Are We Measuring?

Before writing \(O\), \(\Omega\), or \(\Theta\), answer two questions:

1. **Input size:** what quantity measures it?
2. **Cost:** what quantity measures the algorithm's cost?

For a list of \(n\) elements, we usually use \(n\) as the size. For graphs, both vertex count \(|V|\) and edge count \(|E|\) are needed. For a very large integer encoded in binary, representation length is only about \(\log_2 n\) bits, not the numeric value \(n\) itself.

Cost can be:

| Cost type | How it is measured in the model | Examples |
| --- | --- | --- |
| **Time** | Number of basic steps or agreed-upon operations | Comparisons, assignments, element accesses. |
| **Auxiliary space** | Additional memory cells used during processing | Temporary arrays, recursion stack, hash tables. |
| **Total space** | Includes input/output if required by the model | Storing the entire list and output result. |
| **I/O** | Number of block/page reads/writes or queries | Sorting data on disk. |
| **Network** | Number of messages, bytes transferred, exchange rounds | Searching via a remote service. |
| **Other resources** | GPU memory, energy, disk ops, query count | Embedded apps or distributed systems. |

The **cost model** is part of the argument. If we assume comparing two integers takes constant cost, results can change when switching to comparing two long strings or two numbers with millions of bits.

### 1.1. What Is a Cost Function?

Let \(T(x)\) be the number of execution steps on a specific input \(x\). Different inputs of the same size \(n\) can have different costs. We typically define a function of size, such as:

\[
T_{\max}(n)=\max_{\lvert x\rvert=n}T(x),
\]

the **worst-case cost**, assuming the set of size-\(n\) inputs permits taking the maximum. Similarly, one can examine best-case or average-case cost under a specified distribution.

\(O\), \(\Omega\), and \(\Theta\) are applied to **a specific cost function**. Without stating which function is under consideration, "this algorithm is \(O(n)\)" lacks context.

### 1.2. Unit Operations and Scope of Analysis

In the common RAM model, an indexed access and a comparison on fixed-size values are typically counted as \(O(1)\). However:

- Comparing two strings of length \(m\) can take \(O(m)\) in the worst case.
- Adding two integers millions of bits long does not have cost independent of bit count.
- Reading data from a service over a network involves latency, bandwidth limits, and possible errors.

A valid analysis must state appropriate assumptions; not every hardware detail needs to be included from the start, yet expensive operations must never silently be treated as free.

## 2. Big-O Notation: An Asymptotic Upper Bound

Given two functions \(f,g:\mathbb N\to\mathbb R_{\ge0}\), with \(g(n)>0\) from a sufficiently large threshold onward. We write:

\[
\boxed{f(n)\in O(g(n))}
\]

if there exist **constants** \(c>0\) and \(n_0\) such that for **all** \(n\ge n_0\):

\[
0\le f(n)\le c\,g(n).
\]

In introductory literature, writing \(f(n)=O(g(n))\) is also very common; read it as "\(f\) belongs to the class of functions bounded above by \(g\)", **not ordinary algebraic equality**.

Big-O means: **from a sufficiently large threshold onward, \(f\) does not exceed a constant multiple of \(g\)**.

### 2.1. Example: \(3n+7\) Belongs to \(O(n)\)

For \(n\ge1\):

\[
3n+7\le3n+7n=10n.
\]

Choose \(c=10\), \(n_0=1\). Hence:

\[
3n+7\in O(n).
\]

We do not need to prove \(3n+7\le n\); Big-O allows a **constant factor** \(c\) and may ignore small input values below the threshold \(n_0\).

### 2.2. Upper Bounds Are Not Necessarily Tight

For \(n\ge1\), we have:

\[
n\le n^2\le n^3\le2^n
\]

beyond appropriate thresholds for each inequality. Therefore:

\[
3n+7\in O(n),\quad O(n^2),\quad O(n^3),\quad O(2^n).
\]

All four are **valid upper bounds**, yet \(O(n)\) conveys **tighter** information about the growth rate. Saying a linear algorithm is "\(O(n^3)\)" is not wrong as an upper bound, yet discards most of the useful information.

**Big-O does not automatically mean "worst case".** If \(f(n)\) is **expected** cost, \(f(n)\in O(n)\) describes an upper bound on that expectation. If \(f(n)\) is auxiliary memory, it describes a memory upper bound. You must state clearly **which function** is being bounded.

## 3. Omega Notation: An Asymptotic Lower Bound

We write:

\[
\boxed{f(n)\in\Omega(g(n))}
\]

if there exist constants \(c>0\), \(n_0\) such that for all \(n\ge n_0\):

\[
f(n)\ge c\,g(n).
\]

This means that from a sufficiently large size onward, \(f(n)\) is **at least** a constant multiple of \(g(n)\).

### 3.1. Example: \(3n+7\) Belongs to \(\Omega(n)\)

For \(n\ge1\):

\[
3n+7\ge3n.
\]

Choose \(c=3\), \(n_0=1\). Thus \(3n+7\in\Omega(n)\).

### 3.2. Lower Bounds Can Be Very Weak

Since \(n\ge1\), we also have:

\[
3n+7\in\Omega(1).
\]

This statement is true yet does not show linear growth. Similarly, a \(\Theta(n^2)\) function also belongs to \(\Omega(n)\), though the lower bound \(n\) is not tight.

**Distinguish two uses of "lower bound":**

- \(T_A(n)\in\Omega(g(n))\): lower bound of **algorithm A's cost function** in the stated situation.
- "Every algorithm in a model solving problem P needs \(\Omega(g(n))\) operations": **lower bound of the problem** across an entire class of algorithms.

Proving a lower bound for **one algorithm** is not enough to conclude **no faster algorithm exists**.

## 4. Theta Notation: Asymptotically Tight Bound

We write:

\[
\boxed{f(n)\in\Theta(g(n))}
\]

if there exist \(c_1,c_2>0\), \(n_0\) such that for all \(n\ge n_0\):

\[
0\le c_1g(n)\le f(n)\le c_2g(n).
\]

In other words, \(f\) **lies between two constant multiples** of \(g\) from a sufficiently large threshold onward.

Therefore:

\[
\boxed{\Theta(g)=O(g)\cap\Omega(g)}.
\]

\(\Theta\) is called a **tight asymptotic bound** because it provides both an upper and a lower bound of **the same growth order**.

### 4.1. Example with Full Proof

Consider:

\[
f(n)=3n^2+4n+7,\qquad n\ge1.
\]

We have the lower bound:

\[
f(n)\ge3n^2.
\]

Since \(n\ge1\), \(n\le n^2\) and \(1\le n^2\). Hence:

\[
f(n)=3n^2+4n+7\le(3+4+7)n^2=14n^2.
\]

Thus for \(n\ge1\):

\[
3n^2\le f(n)\le14n^2.
\]

Choose \(c_1=3\), \(c_2=14\), \(n_0=1\) and conclude:

\[
\boxed{3n^2+4n+7\in\Theta(n^2)}.
\]

This is a **proof**, not merely a rule of thumb to "take the highest exponent".

### 4.2. Intuition for the Three Bound Types

~~~text
Upper bound O(g):     f(n) lies NO HIGHER THAN c*g(n)
                      for all sufficiently large n.

Lower bound Omega(g): f(n) lies NO LOWER THAN c*g(n)
                      for all sufficiently large n.

Tight bound Theta(g): c1*g(n) <= f(n) <= c2*g(n)
                      for all sufficiently large n.

Note: constants c, c1, c2 and threshold n0
need not be the same across proofs.
~~~

\(f(n)\) and \(g(n)\) need not be close on all small inputs. Asymptotic bounds care about behavior **when \(n\) grows sufficiently large**.

## 5. Proper Reading of Notations and Equivalent Statements

| Statement | Proper interpretation | Interpretation to avoid |
| --- | --- | --- |
| \(f\in O(g)\) | \(f\) has an **asymptotic upper bound** by \(g\). | "\(f\) is always smaller than \(g\)" or "runs in exact \(g\) steps". |
| \(f\in\Omega(g)\) | \(f\) has an **asymptotic lower bound** by \(g\). | "\(\Omega\) means best case". |
| \(f\in\Theta(g)\) | \(f\) grows at the same **asymptotic order** as \(g\). | "Two functions are equal in value". |
| \(f\in O(g)\) yet \(f\notin\Theta(g)\) | Upper bound \(g\) is not tight for \(f\). | "Big-O result is wrong". |
| \(f\in\Theta(g)\) | Both \(f\in O(g)\) and \(f\in\Omega(g)\). | "\(f\) must equal exact \(g\)". |

### 5.1. Symmetry of Theta

If \(f(n)\in\Theta(g(n))\) and both are eventually positive, then also:

\[
g(n)\in\Theta(f(n)).
\]

Because if \(c_1g\le f\le c_2g\), we deduce:

\[
\frac{1}{c_2}f\le g\le\frac{1}{c_1}f.
\]

Conversely, Big-O is **not symmetric**: \(n\in O(n^2)\), yet \(n^2\notin O(n)\).

### 5.2. Inverse Relation Between Upper and Lower Bounds

For eventually positive \(f,g\):

\[
f\in O(g)\quad\Longleftrightarrow\quad g\in\Omega(f).
\]

For instance, \(n\in O(n^2)\) is equivalent to saying \(n^2\in\Omega(n)\). Both statements express the same inequality with the roles of the two functions swapped.

### 5.3. Less Common Notations: \(o\) and \(\omega\)

Besides the three main notations, some texts use:

- \(f\in o(g)\): \(f\) is **strictly smaller in order**, i.e., for every \(c>0\), eventually \(f(n)<c\,g(n)\).
- \(f\in\omega(g)\): \(f\) is **strictly larger in order**, i.e., for every \(c>0\), eventually \(f(n)>c\,g(n)\).

For eventually positive \(g(n)>0\), a **sufficient and convenient** condition is:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\Rightarrow f\in o(g),
\]

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=\infty
\Rightarrow f\in\omega(g).
\]

The corresponding limits are also characterizations under ordinary conditions, though ratios do not always have limits. For example, \(n\log n\in o(n^2)\), while \(n^2\in\omega(n\log n)\).

Specifically:

\[
o(g)\subseteq O(g),\qquad \omega(g)\subseteq\Omega(g).
\]

Do not use uppercase **Omega** for "strictly larger" when only a non-strict lower bound is needed; strictness is the role of lowercase \(\omega\).

## 6. Common Growth Functions

For \(n\ge2\), the following functional forms appear very frequently in algorithm analysis:

| Order | Common name | Example |
| --- | --- | --- |
| \(\Theta(1)\) | Constant | Indexed array access, assuming fixed operation cost. |
| \(\Theta(\log n)\) | Logarithmic | Rounds halving a search interval. |
| \(\Theta(\sqrt n)\) | Square root | Trial division up to \(\lfloor\sqrt n\rfloor\) in a divisibility test. |
| \(\Theta(n)\) | Linear | Single pass over an array, summing. |
| \(\Theta(n\log n)\) | Linearithmic | Merge sort in the standard comparison model. |
| \(\Theta(n^2)\) | Quadratic | Iterating over all index pairs in an array. |
| \(\Theta(n^3)\) | Cubic | Three nested loops with each dimension around \(n\). |
| \(\Theta(2^n)\) | Exponential | Enumerating all \(2^n\) bit strings of length \(n\). |
| \(\Theta(n!)\) | Factorial | Enumerating all permutations of \(n\) distinct elements. |

These are **functional forms**, not promises that every algorithm in the examples has that exact cost once system operations or large-number representations are included.

### 6.1. Comparison Rules as \(n\) Grows

For constants \(k>0\), \(\varepsilon>0\), and base \(a>1\):

\[
\log^k n=o(n^\varepsilon),
\]

\[
n^k=o(a^n).
\]

Logarithmic functions grow slower than any positive power, and any fixed power grows slower than an exponential with base greater than 1.

A typical hierarchy for sufficiently large \(n\):

\[
1\ \prec\ \log n\ \prec\ \sqrt n\ \prec\
n\ \prec\ n\log n\ \prec\ n^2\ \prec\ 2^n\ \prec\ n!.
\]

Here \(\prec\) is used to **illustrate** strict growth relations; it is not a separate defined symbol required in proofs.

### 6.2. Logarithm Base

For bases \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Since \(\frac{1}{\log_b a}\) is a constant, \(\log_2 n\), \(\log_{10}n\), and \(\ln n\) all belong to the same class \(\Theta(\log n)\).

**Exception to note:** if the logarithm base **depends on \(n\)**, the change-of-base factor cannot automatically be treated as a constant.

### 6.3. Coefficients and Lower-Order Terms

With positive coefficients and sufficiently large \(n\):

\[
7n^3+100n^2+3n+1000\in\Theta(n^3).
\]

This holds because lower-order terms become bounded by multiples of the highest-order term. Yet the rule "just keep the largest exponent" is safe only when the **function has a suitable form**, such as a polynomial with a nonzero leading coefficient. Do not apply it mechanically to expressions with cancellations, complex branching, or multiple variables.

## 7. Methods for Proving Asymptotic Bounds

### 7.1. Using Inequalities and Explicit Constants

This method is closest to the **definition**.

To prove:

\[
f(n)=5n\log_2 n+8n+6\in\Theta(n\log n),
\]

consider \(n\ge2\), where \(\log_2n\ge1\), so:

\[
5n\log_2n\le f(n).
\]

Furthermore, \(8n\le8n\log_2n\) and \(6\le6n\log_2n\), giving:

\[
f(n)\le(5+8+6)n\log_2n=19n\log_2n.
\]

Hence:

\[
5n\log_2n\le f(n)\le19n\log_2n
\]

for \(n\ge2\). Conclude \(f(n)\in\Theta(n\log n)\).

### 7.2. Using Ratio Limits When Applicable

If \(g(n)>0\) eventually and:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c,
\qquad 0<c<\infty,
\]

then:

\[
f(n)\in\Theta(g(n)).
\]

Example:

\[
\lim_{n\to\infty}\frac{3n^2+4n+7}{n^2}
=\lim_{n\to\infty}\left(3+\frac4n+\frac7{n^2}\right)=3.
\]

The ratio approaches a finite positive constant, so the two functions share the same asymptotic order.

However, if the limit does not exist, **do not conclude the two functions do not share Theta**. For example:

\[
f(n)=n(2+\sin n)
\]

oscillates within \([n,3n]\), so \(f\in\Theta(n)\) even though \(f(n)/n=2+\sin n\) does not converge.

### 7.3. Using Addition and Multiplication Under Suitable Conditions

For eventually **nonnegative** functions:

- If \(f\in O(g)\), \(h\in O(k)\), then \(f+h\in O(g+k)\).
- If \(f\in\Theta(g)\), \(h\in\Theta(k)\), then \(f+h\in\Theta(g+k)\).
- If \(f\in O(g)\), \(h\in O(k)\), then \(fh\in O(gk)\).
- If \(f\in\Theta(g)\), \(h\in\Theta(k)\), then \(fh\in\Theta(gk)\).

For nonnegative functions, the sum of two terms is typically dominated by the faster-growing term. For example:

\[
n^2+n\log n\in\Theta(n^2).
\]

Do not apply mechanically when terms can be **negative and cancel out**. For instance, \(n^2-n^2+n=n\), not \(\Theta(n^2)\).

## 8. Analyzing Source Code: Single Loops

One starting point is counting executions of basic operations.

~~~python
def sum_values(values):
    total = 0
    for value in values:
        total += value
    return total
~~~

Suppose `values` has \(n\) integers, adding each element is \(O(1)\) in the model, and iterating over an element has constant cost.

- Initialize `total`: \(\Theta(1)\).
- Each element is processed exact once: \(n\) times.
- Each iteration performs a constant amount of work.
- Return final value: \(\Theta(1)\).

Thus the time function has the form:

\[
T(n)=an+b,\qquad a,b>0
\]

under a simple count, so \(T(n)\in\Theta(n)\) for sufficiently large \(n\). **Auxiliary** space consists of just a few variables, \(S(n)\in\Theta(1)\), **excluding** space holding the input list.

### 8.1. Why Do Big-O and Theta Differ?

We can say \(T(n)\in O(n)\), yet the actual proof also yields a lower bound: the loop **traverses all \(n\) elements**, doing positive work each time, so \(T(n)\in\Omega(n)\). Hence \(\Theta(n)\) expresses the cost of **that exact implementation** more completely.

### 8.2. A Single Loop Is Not Always Linear

~~~python
def count_halvings(n):
    if n <= 0:
        raise ValueError("n must be positive")
    count = 0
    while n > 0:
        n //= 2
        count += 1
    return count
~~~

For \(n\ge1\), after \(k\) integer divisions by 2, the remaining value is roughly \(n/2^k\). The number of steps to reach 0 is:

\[
\lfloor\log_2 n\rfloor+1.
\]

Hence iteration count and cost in the fixed-integer operation model are:

\[
T(n)\in\Theta(\log(n+1)).
\]

Simply seeing the keyword `while` is not enough to say \(O(n)\); you must inspect **how the control variable changes**.

### 8.3. Representation Size Can Change the Conclusion

If `n` is a very large integer entered in binary with \(b\) bits, then \(b\approx\log_2n\). A loop dividing `n` by 2 runs about \(b\) iterations, which is linear in the **representation length \(b\)**. Therefore:

> \(\Theta(\log n)\) in the **numeric value \(n\)** is not the same as \(\Theta(\log b)\) in the **bit count \(b\)**.

Moreover, operations on very large integers may no longer be \(O(1)\) if measured bit-by-bit. For rigorous analysis, clearly specify **size parameters** and the **operation model**.

## 9. Analyzing Nested Loops and Uneven Iteration Counts

### 9.1. Two Independent Loops, Each of Length \(n\)

~~~python
def count_all_pairs(values):
    total = 0
    for left in values:
        for right in values:
            total += 1
    return total
~~~

With \(n\) elements, the inner body runs \(n\) times for each of the \(n\) outer iterations, totaling \(n^2\) times. Hence:

\[
T(n)\in\Theta(n^2).
\]

This is the **number of ordered pairs**, including pairs \((i,i)\). If required to consider only distinct-index pairs or unordered pairs, the count may change yet usually stays of order \(n^2\).

### 9.2. Inner Loop Dependent on Outer Loop

~~~python
def count_triangular(n):
    total = 0
    for i in range(n):
        for j in range(i):
            total += 1
    return total


assert count_triangular(4) == 6
~~~

The outer loop goes through \(i=0,\ldots,n-1\); the inner loop runs exact \(i\) times. Total executions:

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}2.
\]

Therefore:

\[
T(n)\in\Theta(n^2)\qquad (n\to\infty).
\]

There need not be **exact \(n^2\) iterations** to belong to \(\Theta(n^2)\). The factor \(1/2\) does not change the asymptotic order.

### 9.3. Two Sequential Loops

~~~python
def two_passes(values):
    count = 0
    for x in values:
        count += 1
    for x in values:
        count += 1
    return count
~~~

Two independent passes total roughly \(2n\) operations, so cost is \(\Theta(n)\), **not** \(\Theta(n^2)\). Approximate rules:

- **Sequential:** usually **add** costs.
- **Independent nested:** usually **multiply** iteration counts.
- **Dependent nested:** **sum** actual iteration counts rather than multiplying mechanically.

### 9.4. What About `break`?

~~~python
def find_index(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1
~~~

If the first element equals the target, 1 check occurs. If the target is at the end or absent, up to \(n\) elements must be checked.

| Cost type | Number of checks | Growth order, for \(n\ge1\) |
| --- | --- | --- |
| Best | 1 | \(\Theta(1)\) |
| Worst | \(n\) | \(\Theta(n)\) |
| Average | Depends on position distribution and absence rate | Undefined without assumptions |

There is no contradiction when an algorithm has **best case \(\Theta(1)\)** and **worst case \(\Theta(n)\)**: these are two **different cost functions**.

## 10. Best, Worst, and Average Cases

Let \(\mathcal I_n\) be the set of valid inputs of size \(n\), and \(T(x)\) be the cost of processing input \(x\).

If extrema exist:

\[
T_{\mathrm{best}}(n)=\min_{x\in\mathcal I_n}T(x),
\]

\[
T_{\mathrm{worst}}(n)=\max_{x\in\mathcal I_n}T(x).
\]

Given a probability distribution \(D_n\) over inputs of size \(n\):

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{x\sim D_n}[T(x)].
\]

**Average case** is well-defined only when **how inputs are distributed** has been stated. "Taking the average" does not automatically mean every input is equally likely.

### 10.1. Linear Search Example

Suppose `target` definitely appears exact once in the list and its position is **uniformly distributed** over the \(n\) positions. The comparison count is \(1,2,\ldots,n\) with equal probability, so:

\[
\mathbb E[C]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
\in\Theta(n).
\]

If the target is absent with significant probability, failing searches may require \(n\) comparisons; the average conclusion must be recomputed from the **new distribution**.

### 10.2. Big-O Does Not Specify "Worst-Case"

The following statements can **simultaneously hold** for linear search:

\[
T_{\mathrm{best}}(n)\in O(1),
\]

\[
T_{\mathrm{worst}}(n)\in O(n),
\]

\[
T_{\mathrm{avg}}(n)\in\Theta(n)
\]

under the average model just stated.

The letter **\(O\)** only says it is an **upper bound** on the function written beside it. "Worst" or "best" comes from **how the cost function is defined**, not from the notation.

### 10.3. Quicksort Example

Quicksort partitions data around a pivot and sorts the two subparts.

- If pivots make partitions **heavily skewed**, an implementation can experience \(T(n)\in\Theta(n^2)\) in the worst case.
- With suitable random pivot selection and standard assumptions, **expected** time is typically \(\Theta(n\log n)\) in comparisons.

Hence, one cannot interpret "quicksort is \(O(n\log n)\)" without specifying **which guarantee** is meant. If referring to the worst case of common quicksort without partition-balance safeguards, that claim can be false.

## 11. Recurrences and Asymptotic Bounds

For recursive algorithms, cost can be described by a **recurrence relation**.

### 11.1. Binary Search

Each iteration or call narrows the search range by roughly half, with constant comparison cost:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1)
\]

on inputs causing the algorithm to keep recursing. With \(T(1)=\Theta(1)\), **worst-case** time is:

\[
T_{\mathrm{worst}}(n)\in\Theta(\log n),\qquad n\ge2.
\]

If the target is hit right at the middle element on the first step, best-case time is \(\Theta(1)\). A recurrence "continuing down one branch" does not necessarily describe all inputs, so it must be tied to the **analyzed case**.

### 11.2. Merge Sort

For \(n\ge2\), two halves are sorted and merged with a linear operation:

\[
T(n)
=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)
+\Theta(n).
\]

For \(n\) a power of 2 to illustrate:

\[
T(n)=2T(n/2)+\Theta(n).
\]

At each depth of the recurrence tree, the total number of elements participating in merging is about \(n\). There are \(\Theta(\log n)\) levels, so:

\[
T(n)\in\Theta(n\log n).
\]

This is a **tight bound** in the stated comparison/merge model, not a statement about milliseconds on every machine.

### 11.3. Looking Only at Recursion Depth Is Not Enough

| Sample recurrence | Cost order | Intuitive reason |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\) | One branch, constant work per level. |
| \(T(n)=2T(n/2)+\Theta(1)\) | \(\Theta(n)\) | Total nodes/leaves grow like \(n\). |
| \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) | Work at each level sums to about \(n\). |
| \(T(n)=3T(n/2)+\Theta(n)\) | \(\Theta(n^{\log_2 3})\) | Work at deeper levels/leaves dominates. |
| \(T(n)=T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) | Sum costs \(n+(n-1)+\cdots+1\). |

These relations model algorithms **having that exact call structure and non-recursive work**. Do not infer cost merely from seeing "two recursive calls" if they may point to **the same cached subproblem**.

### 11.4. When Does the Master Theorem Apply?

A common form:

\[
T(n)=aT(n/b)+f(n),
\]

with constants \(a\ge1\), \(b>1\), classifies solutions by comparing \(f(n)\) with \(n^{\log_b a}\).

For instance, with \(a=b=2\), \(f(n)=\Theta(n)\), we get \(T(n)=\Theta(n\log n)\). Yet recurrences such as:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n)
\]

do not have the standard form with **subproblems of equal size \(n/b\)**, so the basic Master theorem cannot be applied verbatim. One can use a recursion tree, substitution and induction, or other suitable tools.

## 12. Problem Lower Bound Differs from Algorithm Lower Bound

A slow \(\Theta(n^2)\) sorting algorithm does **not** prove the sorting problem must cost \(\Omega(n^2)\). Other sorting algorithms have better time bounds.

To state **how many comparisons the sorting problem requires**, we must specify the **algorithmic model**. A fundamental result:

> Every sorting algorithm **based solely on comparisons** must use \(\Omega(n\log n)\) comparisons in the **worst case** to distinguish all permutations of \(n\) distinct keys.

### 12.1. Proof Idea via Decision Trees

Suppose there are \(n\) distinct keys. There are:

\[
n!
\]

different input orderings corresponding to permutations.

Each comparison between two (distinct) keys yields one of two ordering outcomes. The algorithm can be modeled as a **binary decision tree**. To distinguish all \(n!\) possibilities, the tree must have at least \(n!\) leaves corresponding to possible orderings.

A binary tree of height \(h\) has at most \(2^h\) leaves, so:

\[
2^h\ge n!
\quad\Longrightarrow\quad
h\ge\log_2(n!).
\]

For sufficiently large \(n\), at least \(n/2\) factors in \(n!\) are greater than or equal to \(n/2\), hence:

\[
n!\ge(n/2)^{n/2}.
\]

Therefore:

\[
\log_2(n!)\ge\frac n2\log_2(n/2)
\in\Omega(n\log n).
\]

Thus the decision tree height — i.e., worst-case comparisons — has an \(\Omega(n\log n)\) lower bound.

### 12.2. Why Can Merge Sort Be Called Asymptotically Optimal in This Model?

Merge sort has an **upper bound** of \(O(n\log n)\) comparisons in the worst case. The result just proved shows every **comparison-only** sorting algorithm has a worst-case lower bound of \(\Omega(n\log n)\). Combining both conclusions:

> Merge sort achieves the **asymptotically optimal worst-case comparison order** within the comparison-based sorting class.

From this, one must not infer that merge sort performs the **fewest comparisons at every size**, or is the **fastest in milliseconds** on every machine.

### 12.3. Why Do Counting Sort and Radix Sort Still Exist?

Algorithms like **counting sort** or **radix sort** exploit **key structure**, such as integers in a finite range or digits of keys. They do **not rely solely on pairwise element comparisons**, so the comparison-based sorting lower bound does not apply to them verbatim.

For example, counting sort can run in \(O(n+k)\) time where \(k\) is key-range size, with corresponding memory requirements. If \(k\) is very large relative to \(n\), this may not be a good choice.

**Lower bounds always come with a model and conditions.** Changing the computation model or data assumptions can change the bound.

## 13. Space Analysis: Look Beyond Time Alone

\(O\), \(\Omega\), and \(\Theta\) can describe **any resource function**, not just time.

### 13.1. Iterative and Merge-Based Algorithms

| Algorithm | Time in standard model | Typical auxiliary space |
| --- | --- | --- |
| Linear scan to find maximum | \(\Theta(n)\) | \(\Theta(1)\) |
| Iterative binary search on sorted array | \(O(\log n)\), worst \(\Theta(\log n)\) | \(\Theta(1)\) |
| Array merge sort using temporary array | \(\Theta(n\log n)\) | \(O(n)\), typically \(\Theta(n)\) in standard implementations |
| Graph DFS with visited/stack structures | \(O(|V|+|E|)\) | May be \(O(|V|)\) depending on representation and implementation |
| Enumerating all \(2^n\) bit strings of length \(n\) | Strongly depends at least on output volume | If storing all output, requires corresponding large space |

If a function returns a **new list**, specify whether output space is counted in **auxiliary space**. Some sources separate "auxiliary space" from "output space"; when comparing algorithms, use the same convention.

### 13.2. Recursion Space

A recursive function of depth \(d\) typically requires a stack whose size grows with \(d\) if each call frame uses constant memory.

- Recursive binary search: depth \(O(\log n)\).
- Counting down from \(n\) to 0 recursively: depth \(O(n)\).
- Merge sort: depth \(O(\log n)\), yet the **temporary merge array** can occupy \(O(n)\), so total auxiliary space cannot be concluded from stack alone.

A function with good time complexity whose recursion is too deep can still **overflow the stack**. Space analysis must account for storage structures and runtime limits.

### 13.3. Time–Space Trade-off

For instance, to repeatedly check whether a lesson ID is in a list:

- Linear scan: little auxiliary memory, each query can be \(O(n)\).
- Building a hash table: uses \(O(n)\) memory to store the index, in exchange for typically **expected** \(O(1)\) lookup under appropriate assumptions.
- Pre-sorting: incurs preprocessing cost and uses \(O(\log n)\) binary search per query.

No option is universally optimal without knowing **query count, update capability, available memory, and latency requirements**.

## 14. Amortized Analysis: Do Not Confuse with Average Case

**Amortized analysis** studies the total cost of **a sequence of operations**, even when some individual operations are very expensive.

Consider a **dynamic array** whose capacity doubles when full:

- Appending when space remains: constant work.
- When full: allocate a larger new array and copy all old elements; a single append can cost \(\Theta(n)\) with \(n\) existing elements.

Yet if capacity grows by a fixed factor greater than 1, the total number of elements copied across \(N\) appends, starting from a small array, is bounded by a geometric series.

With capacities \(1,2,4,8,\ldots\), the total number of elements copied before holding \(N\) elements is less than roughly:

\[
1+2+4+\cdots+2^{\lfloor\log_2N\rfloor}
<2N
\]

under a sufficient bound. Adding \(N\) basic insertions, total work across \(N\) appends is \(O(N)\). Therefore, the **amortized cost per insertion** is \(O(1)\).

### 14.1. Three Statements That Are Not the Same

| Statement | Meaning |
| --- | --- |
| A single `append` has **worst-case \(O(n)\)** | True when \(n\) elements must be copied during expansion. |
| The **amortized** cost of `append` is **\(O(1)\)** | Total cost of a sequence of \(N\) appends is \(O(N)\) under the stated expansion strategy. |
| **Expected** cost is **\(O(1)\)** | Requires a **probability model**; not synonymous with amortized reasoning. |

Amortized analysis does not require assuming random inputs. It can give a total-cost bound **over all valid sequences of operations** under the data structure's assumptions.

### 14.2. Implications for Real Systems

An operation with \(O(1)\) amortized cost can still exhibit **large latency spikes** during memory reallocation. If an application needs responses within very tight deadlines, an amortized bound does not replace **per-operation worst-case bounds**.

## 15. When Inputs Have Multiple Size Variables

Not every problem has a single \(n\). For graphs:

\[
T(|V|,|E|)\in O(|V|+|E|)
\]

is a common statement for BFS or DFS on adjacency lists in a suitable operation model.

Do not arbitrarily write \(O(n)\) without defining \(n\) as the **sum of vertices and edges** or another explicit quantity.

### 15.1. Two Lists of Different Lengths

If two lists of lengths \(n\) and \(m\) must be scanned once:

\[
T(n,m)\in\Theta(n+m).
\]

If for each element of the first list we compare against every element of the second:

\[
T(n,m)\in\Theta(nm)
\]

in the full-loop, constant-comparison model.

You cannot automatically replace \(n+m\) with \(2n\) or \(nm\) with \(n^2\) unless a relationship between \(n\) and \(m\) is assumed.

### 15.2. Bounds by Vertex and Edge Counts

In a simple undirected graph with \(|V|=v\), the edge count is bounded by \(0\le |E|\le v(v-1)/2\). Hence \(O(v+|E|)\) graph-traversal time can be \(O(v)\) for very sparse graphs and up to \(O(v^2)\) for dense graphs.

Yet if represented by an **adjacency matrix**, finding adjacent vertices may have to scan \(v\) cells per vertex, making the runtime of a standard traversal \(O(v^2)\) even when there are few edges. **Data structures** are an essential part of the cost model.

## 16. Asymptotics and Actual Performance Are Not Identical

Suppose two approaches have approximate times:

\[
T_A(n)=1000n,\qquad T_B(n)=n^2.
\]

Algorithm A has order \(\Theta(n)\), B has order \(\Theta(n^2)\). For \(n=10\):

\[
T_A(10)=10\,000,\qquad T_B(10)=100,
\]

so B can take fewer steps in the assumed model. For \(n=10\,000\):

\[
T_A(10\,000)=10^7,\qquad T_B(10\,000)=10^8,
\]

A can take fewer steps.

This illustrates why **a smaller asymptotic order does not guarantee being faster at every size**. Constant factors, crossover points, and practical size ranges still matter.

### 16.1. Constant Factors Are Not "Meaningless"

In growth-order analysis, \(1000n\) and \(n\) both belong to \(\Theta(n)\). Yet in deployment, a factor-of-1000 difference can determine product latency. Asymptotic notation **deliberately omits** constants to focus on growth rate; it does not claim constants are unimportant for performance.

### 16.2. Caches, Allocations, and Data Characteristics

Two \(\Theta(n)\) algorithms can differ in performance due to:

- **Memory locality:** sequential access generally uses caches better than random access.
- **Allocation and copying:** creating many temporary arrays costs time and RAM.
- **Branch prediction and vectorization:** control structures affect CPU optimization capability.
- **Language and runtime:** interpreter overhead, garbage collector, compiler, and libraries.
- **Data distribution:** sorted, duplicated, very sparse, or very dense inputs.

Choosing an algorithm should combine **proving bounds** and **measuring on representative data**, not relying solely on a Big-O table.

### 16.3. When Data Lives Over a Network or in a Database

Suppose we want to find a lesson ID in a database. Code that calls an API once may look like "\(O(1)\) in Python statements", yet the query underneath may need to:

- Scan many data pages.
- Access a B-tree/B+tree index.
- Wait on lock or transaction resources.
- Transmit results over the network.

End-to-end cost may depend on record count, page count, index type, selectivity, network latency, and exchange rounds. Thus, system analysis requires choosing **appropriate metrics**: I/O operations, network bytes, query latency, or total CPU work.

### 16.4. Algorithmic Complexity and Resource Limits

A program with \(O(n\log n)\) time and \(O(n)\) auxiliary space may still fail to run when \(n\) is too large for RAM. Conversely, a program using less memory must sometimes trade off with multiple data passes.

Big-O describes **theoretical growth**; implementation decisions must also consider **resource limits and business requirements**.

## 17. Common Interpretation Errors

| Error-prone statement | Problem | Accurate interpretation |
| --- | --- | --- |
| "Big-O is worst-case runtime." | \(O\) is an **upper bound** on whichever cost function is specified. | Write `T_worst(n) ∈ O(n)` if speaking of worst case. |
| "Omega is best case." | \(\Omega\) is a **lower bound**, not an input-case selector. | `T_worst(n) ∈ Ω(n)` can also be completely true. |
| "Theta means running exact \(n^2\) steps." | \(\Theta\) drops constants and lower-order terms. | \(\Theta(n^2)\) means sandwiched between two multiples of \(n^2\) eventually. |
| "An \(O(n)\) algorithm cannot be \(O(n^2)\)." | Upper bounds need not be tight. | A linear algorithm also belongs to \(O(n^2)\). |
| "Two loops are always \(O(n^2)\)." | They may be sequential or have dependent bounds. | Count actual iterations. |
| "One `for` loop guarantees \(O(n)\)." | Operations inside may cost \(O(n)\). | Analyze the entire loop body. |
| "Take the largest exponent for every expression." | False if cancellations or multiple parameters exist. | Use inequalities and specific value domains. |
| "\(O(\log n)\) means log is always small in real time." | Operation and I/O costs can be large. | Distinguish step count from real time. |
| "Hash lookup is always \(O(1)\)." | Collisions, table resizing, and key hashing costs exist. | State expected/amortized assumptions and worst case. |
| "Quicksort is always \(O(n\log n)\)." | Worst case of common partitioning can be \(\Theta(n^2)\). | Specify worst-case or expected-case. |
| "Algorithm A has a lower bound, so the problem is optimal up to that." | Algorithm B might be better. | Prove a lower bound for **every algorithm in the model**. |
| "Space is \(O(1)\) because there are only a few variables." | The function may allocate temporary arrays or deep stacks. | Count allocations, recursion, and output conventions. |
| "Smaller growth rate is always faster." | Constants and small sizes can reverse the outcome. | Measure on real data, consider crossover points. |

### 17.1. Be Careful Saying "Faster" from Big-O Results

Suppose:

\[
T_A(n)\in O(n),\qquad T_B(n)\in O(n^2).
\]

From these two **upper bounds** alone, we **cannot** necessarily deduce that algorithm A grows slower than algorithm B: \(T_B(n)\) could actually belong to \(\Theta(1)\) or \(\Theta(n)\) and still satisfy \(O(n^2)\).

To assert claims about growth orders, use **tight bounds**, such as:

\[
T_A(n)\in\Theta(n),\qquad T_B(n)\in\Theta(n^2).
\]

Then \(T_A\) grows asymptotically slower than \(T_B\), though not necessarily faster at every small size.

### 17.2. "Upper Bound" Does Not Mean "Never Exceeded"

The Big-O definition allows choosing \(n_0\). For sizes \(n<n_0\), the inequality used in the proof is **not required to hold**. And even for \(n\ge n_0\), the bound is \(c\,g(n)\), **not necessarily raw \(g(n)\)**.

### 17.3. Function Classes Do Not Form a Total Order

Some functions grow at different rates along subsequences of \(n\), preventing simple comparison via \(\Theta\).

For example, define:

\[
f(n)=
\begin{cases}
n,&n\text{ even},\\
n^2,&n\text{ odd}.
\end{cases}
\]

We have \(f\in O(n^2)\) and \(f\in\Omega(n)\), yet neither:

\[
f\in\Theta(n)\quad\text{nor}\quad f\in\Theta(n^2).
\]

On odd \(n\), \(f(n)/n=n\) grows unbounded; on even \(n\), \(f(n)/n^2=1/n\) approaches 0. This shows that **upper and lower bounds do not necessarily meet at the same order**.

## 18. Procedure for Analyzing an Algorithm from Scratch

When given a program snippet, you can apply the following procedure.

**Step 1 — Choose size parameters.** Is it \(n\) elements, \(|V|+|E|\), bit count, character count, or query count? Is more than one variable needed?

**Step 2 — Choose cost type.** CPU time, comparison count, auxiliary space, I/O, or end-to-end latency?

**Step 3 — State input type.** Worst, best, average under which distribution, or expectation over random choices?

**Step 4 — Choose basic operations.** Are accesses, comparisons, and data-structure operations truly \(O(1)\) in the model?

**Step 5 — Count work.** Examine sequential blocks, nested loops, conditional branches, preprocessing operations, and function calls.

**Step 6 — If recursive, write a recurrence.** Record subproblem count, subproblem sizes, divide/combine costs, and base cases.

**Step 7 — Prove bounds.** Find a reasonable \(g(n)\), then use inequalities, sums/products, limits, or recurrence trees. If \(\Theta\) is needed, provide **both upper and lower bounds**.

**Step 8 — Analyze memory.** Account for temporary arrays, data structures, stack, buffers, and input/output conventions.

**Step 9 — Check edge cases.** \(n=0,1\), duplicates, unsorted data, dense/sparse graphs, out-of-RAM data sources, and large-integer types.

**Step 10 — Interpret results.** State which bound, on which quantity, valid in which model, and do not conclude beyond the scope of the proof.

### 18.1. Concise Report Template

~~~text
Algorithm name:
  ...

Input and size:
  ...

Measured quantity:
  Comparison count / time / auxiliary space / I/O.

Assumptions:
  Example: sorted array, O(1) indexed access.

Scenario type:
  Worst-case / best-case / expected / amortized.

Work model:
  Loops / counting / recurrence.

Upper-bound proof:
  Choose c, n0 or work-counting argument.

Lower-bound proof:
  If Theta is needed, show operations cannot be fewer.

Conclusion:
  T(n) in O(...), Omega(...), or Theta(...).
  Auxiliary space S(n) in ...

Scope limitations:
  Which assumptions might fail in real deployment?
~~~

## 19. Exercises with Guided Solutions

### Exercise 1 — Identifying Upper, Lower, and Tight Bounds

**Prompt:** Given \(f(n)=7n^2+2n+9\), prove \(f\in\Theta(n^2)\).

**Solution hint:** For \(n\ge1\), \(f(n)\ge7n^2\). Also \(2n\le2n^2\) and \(9\le9n^2\), so \(f(n)\le18n^2\). Choose \(c_1=7,c_2=18,n_0=1\). Conclude \(\Theta(n^2)\).

### Exercise 2 — Big-O May Not Be Tight

**Prompt:** \(f(n)=n\). Are the statements \(f\in O(n)\), \(f\in O(n^2)\), \(f\in\Omega(n)\), and \(f\in\Theta(n^2)\) true or false?

**Solution hint:** the first three statements are **true** (for \(n\ge1\)); \(\Theta(n^2)\) is **false** because \(f(n)/n^2=1/n\to0\), so no lower bound \(c\,n^2\) with \(c>0\) exists for all sufficiently large \(n\).

### Exercise 3 — Two Sequential vs. Nested Loops

**Prompt:** One function traverses an array of length \(n\) twice sequentially; another traverses \(n\) elements and inside each iteration traverses \(n\) elements. What are the time orders if loop bodies cost constant time?

**Solution hint:** the first function runs roughly \(2n\) steps, \(\Theta(n)\); the second runs \(n^2\) steps, \(\Theta(n^2)\). "Has two `for` loops" does not suffice to determine complexity.

### Exercise 4 — Triangular Loop

**Prompt:** Compute the body execution count:

~~~python
for i in range(n):
    for j in range(i + 1):
        work()
~~~

**Solution hint:** the sum is \(1+2+\cdots+n=n(n+1)/2\), hence \(\Theta(n^2)\) if `work()` costs \(\Theta(1)\).

### Exercise 5 — Doubling Loop

**Prompt:** For \(n\ge1\), consider:

~~~python
i = 1
while i < n:
    i *= 2
~~~

**Solution hint:** after \(k\) iterations, \(i=2^k\). The minimum iterations for \(2^k\ge n\) is \(\lceil\log_2n\rceil\). For \(n\ge2\), time is \(\Theta(\log n)\); for \(n=1\) zero iterations run. If an expression convenient for small sizes is wanted, use \(O(\log(n+1))\) or additionally describe the fixed cost of the initial check.

### Exercise 6 — Best-Case and Worst-Case

**Prompt:** Sequentially search for an element in an \(n\)-element array, stopping when the target is found. State best-case and worst-case time orders.

**Solution hint:** best case, target at the first position: \(\Theta(1)\). Worst case, target at the end or absent: \(\Theta(n)\). No need to state average case if no distribution was specified.

### Exercise 7 — Solving a Recurrence

**Prompt:** Given:

\[
T(n)=2T(n/2)+\Theta(n),\quad T(1)=\Theta(1),
\]

where \(n\) is a power of 2. Prove the growth order.

**Solution hint:** each level has \(\Theta(n)\) total work, tree depth is \(\Theta(\log n)\), so total is \(\Theta(n\log n)\). This is the basic model of merge sort.

### Exercise 8 — Two Independent Parameters

**Prompt:** Given two lists of \(n\) and \(m\) elements. An algorithm checks all pairs consisting of one element from each list. What time is correct?

**Solution hint:** there are \(nm\) pairs, cost \(\Theta(nm)\) if each pair check is constant. Do not write \(\Theta(n^2)\) unless \(m=\Theta(n)\) is known.

### Exercise 9 — Recursion Memory

**Prompt:** A recursive function halves an array and solves only one half, each call using \(O(1)\) local variables. Estimate stack memory.

**Solution hint:** recursion depth \(O(\log n)\), so stack \(O(\log n)\). With a matching lower bound on frame count and positive cost per frame, one can say \(\Theta(\log n)\). If the function creates subarray copies, copy memory must be **added**; stack bound alone does not give total auxiliary space.

### Exercise 10 — Sorting Lower Bound

**Prompt:** A student says: "Merge sort is \(O(n\log n)\), so every sorting algorithm requires \(\Omega(n\log n)\)." What is missing from the argument?

**Solution hint:** an upper bound of **one algorithm** does not prove a lower bound for **the entire problem**. One must separately prove that every algorithm in a model, such as **comparison-based sorting**, must perform at least \(\Omega(n\log n)\) comparisons in the worst case.

### Exercise 11 — Amortization and Expensive Operations

**Prompt:** A dynamic array doubles capacity when full. A single append may require copying \(n\) elements. Why is the amortized cost still said to be \(O(1)\) per append?

**Solution hint:** expansions occur at geometrically growing capacities. The total number of elements copied across \(N\) appends is \(O(N)\), so total cost is \(O(N)\); dividing by \(N\) operations gives an amortized bound of \(O(1)\). This does **not** make the worst case of a single append \(O(1)\).

### Exercise 12 — Stating System Scope Accurately

**Prompt:** An application calls an API to search for a lesson exact once and says "search time is \(O(1)\) because there is only one call". Is this statement sufficient?

**Solution hint:** insufficient. A single application-side call can trigger database queries, disk reads, network processing, and lock waits; end-to-end cost depends on downstream parameters. One can only say **the number of API calls at that code site is constant** if actually true; one must not infer system-wide search time is \(O(1)\) in record count.

## 20. End-of-Lesson Review Checklist

~~~text
[ ] I have defined input size (n, m, |V|, |E|, bit count...).
[ ] I know whether I am measuring time, memory, or another resource.
[ ] I have stated best-case, worst-case, expected, or amortized.
[ ] I specified the cost of basic operations in the model.
[ ] I do not confuse O with worst-case or Omega with best-case.
[ ] I distinguish upper bound, lower bound, and tight bound.
[ ] When using Theta, I have both O and Omega proofs.
[ ] I correctly counted sequential / nested / dependent loops.
[ ] For recursion, I have a valid recurrence and base case.
[ ] I accounted for temporary space, stack, preprocessing, and output when needed.
[ ] I do not infer a whole-problem lower bound from a single algorithm.
[ ] I only compare results sharing the same model and parameters.
[ ] I noted constants, actual sizes, cache, I/O, and network.
~~~

**Conclusion:** **\(O\)** notation gives an asymptotic **upper bound**, **\(\Omega\)** a **lower bound**, and **\(\Theta\)** a **tight bound** when both sides share the same order. They describe the behavior of **a defined cost function** beyond a sufficiently large size, rather than giving exact runtimes, automatically specifying best/worst cases, or replacing input conditions and computation models.

Knowing how to prove and interpret these bounds helps move from observing "the program looks fast" to structured reasoning about **algorithms, data structures, memory, and complexity**. When combined with measurements on operating systems, databases, networks, and realistic loads, asymptotic analysis becomes a decision-making tool: selecting methods that are **correct**, **scalable**, and **aligned with system costs**.
