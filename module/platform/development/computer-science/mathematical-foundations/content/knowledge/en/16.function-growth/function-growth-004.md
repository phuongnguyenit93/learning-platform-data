# Asymptotic upper bounds with Big-O notation

When analyzing an algorithm, we often want to know how the amount of work grows as the input size gets larger. Running time can involve many operations, constants, and machine-dependent details. Instead of measuring milliseconds, we describe the growth rate using a function of the input size and focus on behavior when the size is sufficiently large.

**Big-O notation** expresses an asymptotic upper bound: from a sufficiently large input size onward, the function under consideration grows no faster than a constant multiple of the bounding function. For example, \(3n+7\) belongs to \(O(n)\), while \(5n^2+3n+8\) belongs to \(O(n^2)\). This notation helps ignore constants and lower-order terms when comparing growth trends.

Big-O is a mathematical descriptive tool. It does not by itself tell how many seconds an algorithm takes to run, nor does it by itself specify whether the case being analyzed is best-case, average-case, or worst-case. To draw a valid conclusion, one must specify the cost function, the input size, and the computation model assumptions before applying the notation.

This lesson belongs to the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, where learners build mathematical foundations to analyze algorithm growth and reason about correctness using functions, inequalities, and asymptotic notation.

## Learning objectives

After this lesson, learners can:

- State the formal definition of \(O(g(n))\).
- Explain the roles of the constant c and threshold \(n_0\).
- Prove that a function belongs to a Big-O class using inequalities.
- Recognize tight vs. loose upper bounds and understand that Big-O is not necessarily the best bound.
- Simplify polynomials and common expressions to the appropriate growth class.
- Use sum, product, and function-comparison rules to derive Big-O bounds.
- Analyze single loops, nested loops, factor-scaling loops, and sequential code blocks.
- Distinguish Big-O from \(\Omega\), \(\Theta\) and from best, average, and worst cases.
- Avoid common misconceptions when using Big-O to describe program performance.

## 1. Why is growth notation needed?

Suppose two algorithms solve the same problem. For small inputs, algorithm A performs about \(100n\) operations, while algorithm B performs about \(n^2\) operations. When n is small, the constant 100 can cause A to spend more operations than B. Yet when n grows sufficiently large, the quadratic term will far exceed the linear term.

Asymptotic analysis focuses on the trend as n approaches infinity. We typically ignore:

- Constant multiplicative coefficients in front of a function.
- Terms with lower growth rates in a sum.
- A finite number of small input values, as long as a sufficiently large threshold \(n_0\) can be chosen.

We keep the feature that dominates the long-term growth rate. For instance:

\[
7n^2+4n+20
\]

has the quadratic term dominating when n is large, so it belongs to \(O(n^2)\).

### 1.1. Cost function in terms of input size

The symbol n typically represents the input size, for example:

- Number of elements in an array.
- Number of vertices or edges in a graph.
- Number of characters in a string.
- Number of bits used to represent an integer.
- Number of records to process.

The function \(T(n)\) can represent the number of primitive operations, execution steps, or another cost quantity. When using Big-O, one must clarify what quantity T(n) measures and what n represents.

For example, if an algorithm traverses an array of n elements once and each element requires a constant number of operations, we can model it as:

\[
T(n)=an+b
\]

with non-negative constants a and b. When n is large, the linear part dominates.

### 1.2. Asymptotic upper bound

Saying \(T(n)\) belongs to \(O(g(n))\) means there exists a constant c such that:

\[
T(n)\leq c\,g(n)
\]

for all sufficiently large n. The function g is an upper bound on growth rate, up to multiplication by a constant.

For example, \(n\) belongs to \(O(n^2)\) for sufficiently large n, even though \(O(n)\) is a tighter bound. Thus, a Big-O statement can be true yet not very informative if the chosen bound is too loose.

## 2. Formal definition of Big-O

Let \(f(n)\) and \(g(n)\) be two functions that are non-negative from some threshold onward, with \(g(n)>0\) for sufficiently large n. We say:

\[
\boxed{f(n)\in O(g(n))}
\]

if there exist real constant \(c>0\) and integer \(n_0\) such that:

\[
\boxed{0\leq f(n)\leq c\,g(n)
\quad\text{for all }n\geq n_0}
\]

This is the exact definition of an asymptotic upper bound.

### 2.1. Role of c

The constant c allows f to be larger than g by a fixed factor. Big-O does not require \(f(n)\leq g(n)\); it only requires f to be bounded by \(c g(n)\) beyond a threshold.

Example:

\[
f(n)=8n+12,\qquad g(n)=n
\]

For \(n\geq1\):

\[
8n+12\leq8n+12n=20n
\]

Hence one can choose c = 20.

### 2.2. Role of \(n_0\)

The threshold \(n_0\) allows ignoring a finite number of small input sizes. The inequality only needs to hold for all \(n\geq n_0\).

Example:

\[
f(n)=n^2-10n+20
\]

At some small values of n, the expression may be negative or not yet bounded in the desired way. But when n is sufficiently large, we can find c and \(n_0\) to establish an upper bound. In algorithm analysis, cost functions are usually non-negative; the general definition still emphasizes that finite initial behavior does not determine the asymptotic class.

### 2.3. Big-O is a set of functions

The notation \(O(g(n))\) actually represents the set of all non-negative functions eventually bounded by a constant multiple of g:

\[
O(g(n))=
\{f(n)\mid \exists c>0,n_0:
0\leq f(n)\leq c g(n),\ n\geq n_0\}
\]

Therefore, the formal way to write it is:

\[
f(n)\in O(g(n))
\]

In algorithm literature, people often write the shorthand \(f(n)=O(g(n))\). The equals sign here is a notational convention for membership in a growth class, not pointwise equality of two functions for every n.

### 2.4. An upper bound is not necessarily the best bound

For \(f(n)=n\), the following statements are all true:

\[
n\in O(n),\quad n\in O(n^2),\quad n\in O(n^3)
\]

However, \(O(n)\) describes the growth rate of f more closely. When reporting complexity, we usually choose the simplest and tightest upper bound we can prove.

Big-O does not mean "grows exactly as". To describe an upper and lower bound of the same order, we use \(\Theta\) notation, which will be distinguished later.

## 3. How to prove a function is in Big-O

To prove \(f(n)\in O(g(n))\), we need to provide two specific constants:

- \(c>0\).
- \(n_0\) such that the inequality holds for all \(n\geq n_0\).

Then prove:

\[
0\leq f(n)\leq c\,g(n)
\]

There is no need to find the smallest c or the smallest \(n_0\). Just one pair of values satisfying the definition suffices.

### 3.1. Example: prove \(3n+7\in O(n)\)

For all \(n\geq1\), we have \(7\leq7n\). Therefore:

\[
3n+7\leq3n+7n=10n
\]

Choose \(c=10\), \(n_0=1\). Then:

\[
0\leq3n+7\leq10n
\quad\text{for all }n\geq1
\]

Hence:

\[
\boxed{3n+7\in O(n)}
\]

### 3.2. Example: prove \(5n^2+3n+8\in O(n^2)\)

For \(n\geq1\):

\[
n\leq n^2,\qquad1\leq n^2
\]

Multiply by the corresponding coefficients:

\[
3n\leq3n^2,\qquad8\leq8n^2
\]

Add the inequalities:

\[
5n^2+3n+8
\leq5n^2+3n^2+8n^2
=16n^2
\]

Choose \(c=16\), \(n_0=1\). Thus:

\[
\boxed{5n^2+3n+8\in O(n^2)}
\]

### 3.3. Example: prove \(n\log n\in O(n^2)\)

For \(n\geq2\), we have \(\log_2 n\leq n\). Multiply both sides by non-negative n:

\[
n\log_2 n\leq n^2
\]

Choose \(c=1\), \(n_0=2\). Therefore:

\[
n\log n\in O(n^2)
\]

A fixed logarithm base does not affect the Big-O class because:

\[
\log_b n=\frac{\log_a n}{\log_a b}
\]

for valid bases a, b; two logarithms only differ by a constant factor.

### 3.4. Proof by bounding each term

For a polynomial:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0
\]

where the coefficients are fixed and k is the highest degree with a nonzero coefficient, we can bound lower powers by \(n^k\) when \(n\geq1\):

\[
n^i\leq n^k\quad\text{if }0\leq i\leq k
\]

For non-negative coefficients, it follows that:

\[
f(n)\leq(a_k+a_{k-1}+\cdots+a_0)n^k
\]

Hence the polynomial belongs to \(O(n^k)\). If coefficients have negative signs, one can bound the absolute value of each term or choose a sufficiently large threshold to handle the signs and non-negativity of the cost function.

### 3.5. How to present a complete proof

A clear solution typically follows this structure:

1. State the function f and the bounding function g.
2. Choose a convenient threshold \(n_0\).
3. Use inequalities valid for \(n\geq n_0\).
4. Choose a sufficiently large constant c.
5. Conclude according to the definition of Big-O.

For example, simply writing "drop constants and take the highest degree" is a simplification intuition, not a formal proof. When a problem asks for a proof, state the inequalities and constants.

## 4. Algebraic rules of Big-O

The rules below help derive bounds on compound expressions from bounds on their individual components. Assume the functions are non-negative for sufficiently large n.

### 4.1. Dropping constant factors

For a constant \(a>0\):

\[
O(a\,g(n))=O(g(n))
\]

Because a can be absorbed into the constant c in the definition. Example:

\[
O(7n)=O(n)
\]

### 4.2. Sum rule

If:

\[
f(n)\in O(g(n)),\qquad
h(n)\in O(k(n))
\]

then:

\[
f(n)+h(n)\in O(g(n)+k(n))
\]

In common cases, if g and k are non-negative, one can use:

\[
O(g(n))+O(k(n))
\subseteq O(\max(g(n),k(n)))
\]

with \(\max\) understood pointwise for each n and sufficiently large positive functions.

In particular:

\[
O(n)+O(n^2)=O(n^2)
\]

because \(n\leq n^2\) when \(n\geq1\).

### 4.3. Product rule

If:

\[
f(n)\in O(g(n)),\qquad
h(n)\in O(k(n))
\]

then:

\[
f(n)h(n)\in O(g(n)k(n))
\]

Example:

\[
O(n)\cdot O(\log n)=O(n\log n)
\]

The rule assumes the involved functions are non-negative or treated with absolute values when needed.

### 4.4. Raising to a fixed power

If \(f(n)\in O(g(n))\), for non-negative functions and a fixed positive integer exponent k, then:

\[
f(n)^k\in O(g(n)^k)
\]

Example:

\[
(O(n))^3=O(n^3)
\]

### 4.5. Adding a constant

For a positive constant b:

\[
O(g(n))+b=O(g(n))
\]

provided g does not approach 0 in a way that makes the constant dominate; in complexity analysis one usually considers \(g(n)\geq1\) from some threshold onward. Example:

\[
O(n)+12=O(n)
\]

### 4.6. Maximum rule

For non-negative functions:

\[
f(n)+g(n)\leq2\max(f(n),g(n))
\]

Therefore, the sum of a finite number of functions can be bounded by the largest function multiplied by a fixed number of terms. This is the basis for keeping the fastest growth rate when adding costs.

## 5. Common growth classes

When analyzing algorithms, several function classes appear frequently. The following table orders common growth rates from slowest to fastest, for sufficiently large n:

| Class | Function example | Interpretation |
|---|---|---|
| Constant | \(1\) | Independent of n |
| Logarithmic | \(\log n\) | Grows very slowly |
| Linear | \(n\) | Grows proportionally to size |
| Linearithmic | \(n\log n\) | Common in efficient sorting |
| Quadratic | \(n^2\) | Common in two nested loops |
| Cubic | \(n^3\) | Can appear in three nested loops |
| Exponential | \(2^n\) | Grows very fast |
| Factorial | \(n!\) | Grows faster than any fixed-base exponential |

Common asymptotic growth relation:

\[
1\prec\log n\prec n\prec n\log n
\prec n^2\prec n^3\prec2^n\prec n!
\]

The symbol \(\prec\) here indicates that the function on the left grows slower than the function on the right in an asymptotic sense, not a comparison at every small n.

### 5.1. Constant: \(O(1)\)

An algorithm whose number of operations stays constant as n increases is said to take constant time:

\[
T(n)=7
\]

Hence \(T(n)\in O(1)\).

Example: accessing an array element by index in a random-access array model, assuming reading a cell has constant cost.

### 5.2. Logarithmic: \(O(\log n)\)

If each step reduces the problem size by a fixed ratio, the number of steps is typically proportional to the logarithm of n.

For example, binary search on a sorted array eliminates half of the search space after each comparison. After k steps, the remaining region has size approximately:

\[
\frac{n}{2^k}
\]

When at most one element remains:

\[
\frac{n}{2^k}\leq1
\quad\Longrightarrow\quad
k\geq\log_2 n
\]

Thus the number of steps is \(O(\log n)\).

### 5.3. Linear: \(O(n)\)

If an algorithm processes each element a fixed number of times, the total number of operations is proportional to n:

\[
T(n)=an+b
\]

with fixed a, b. Dropping constants and lower-order terms gives \(T(n)\in O(n)\).

Example: computing the sum of elements in an array with one pass.

### 5.4. Linearithmic: \(O(n\log n)\)

Some algorithms divide data into parts and perform linear total work at each level, while the number of levels is logarithmic. The total cost has the form:

\[
T(n)\approx n\cdot\log n
\]

This is a common growth class in sorting algorithms such as merge sort and heap sort under the standard model.

### 5.5. Polynomial: \(O(n^k)\)

For a non-negative constant k, the function \(n^k\) is polynomial in n. An algorithm with cost \(O(n^k)\) is said to run in polynomial time in the input size.

For example, three nested loops, each running n times, can produce \(n^3\) combinations of operations. However, one must read loop scopes carefully: three sequential loops usually produce a linear sum, whereas three nested loops can produce the product \(n^3\).

### 5.6. Exponential: \(O(c^n)\)

For a constant \(c>1\), the function \(c^n\) grows exponentially. An algorithm that tries all bit strings of length n has \(2^n\) candidates, so the number of candidates alone is exponential.

An exponential with base greater than 1 grows faster than every polynomial of fixed degree when n is sufficiently large. Therefore, brute-force algorithms over a \(2^n\) space are usually suitable only for small n or when additional pruning techniques are used.

### 5.7. Factorial: \(O(n!)\)

If an algorithm examines all permutations of n elements, the number of cases is:

\[
n!=n(n-1)\cdots2\cdot1
\]

Hence an algorithm traversing all permutations has at least \(n!\) candidates. Factorials grow faster than \(c^n\) for any fixed base c when n is sufficiently large.

## 6. Dropping lower-order terms and constant factors

A practical rule of thumb is to keep the fastest-growing term in a finite sum of terms with different growth rates.

Example:

\[
T(n)=4n^3+12n^2+9n+100
\]

When \(n\geq1\):

\[
n^2\leq n^3,\quad n\leq n^3,\quad1\leq n^3
\]

Therefore:

\[
T(n)\leq(4+12+9+100)n^3=125n^3
\]

It follows that:

\[
T(n)\in O(n^3)
\]

The coefficients 4, 12, 9, 100 do not change the growth class. The terms \(n^2\), n, and the constant are also bounded by a multiple of \(n^3\).

### 6.1. Do not drop the largest-order term because of its coefficient

Consider:

\[
T(n)=1000n+2n^2
\]

Even though the coefficient of n is much larger than the coefficient of \(n^2\), when n is sufficiently large, \(2n^2\) dominates \(1000n\). We have:

\[
T(n)\in O(n^2)
\]

The order of the function matters more than fixed coefficients in asymptotic analysis.

### 6.2. A function can belong to multiple Big-O classes

Since \(n\leq n^2\leq2^n\) when n is sufficiently large, we have:

\[
O(n)\subseteq O(n^2)\subseteq O(2^n)
\]

In the sense of function sets, every function bounded by a multiple of n is also bounded by a multiple of \(n^2\) past some threshold. When reporting an algorithm, choosing an overly wide class can lose comparative information.

## 7. Big-O analysis of loops

To analyze a code snippet, count how many times primitive operations are executed in terms of n. Then simplify the counting function to its growth class.

### 7.1. Single linear loop

~~~text
for i = 0 to n - 1:
    process(A[i])
~~~

The loop body runs n times. If the process operation has constant cost, we have:

\[
T(n)=an+b
\]

with fixed a, b. Therefore:

\[
T(n)\in O(n)
\]

### 7.2. Two nested loops

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        process(i, j)
~~~

For each value of i, the j loop runs n times. The i loop has n values, so the inner body runs:

\[
n\cdot n=n^2
\]

times. If each processing step takes constant time:

\[
T(n)\in O(n^2)
\]

### 7.3. Two sequential loops

~~~text
for i = 0 to n - 1:
    process(i)

for j = 0 to n - 1:
    process(j)
~~~

The first loop runs n times, and the second loop also runs n times. The total is:

\[
T(n)=an+bn+c
\]

with fixed a, b, c. Therefore:

\[
T(n)\in O(n)
\]

Two sequential loops do not automatically create \(O(n^2)\). Only when the execution count of one loop depends on that of the other in a nested manner can the operation count be a product.

### 7.4. Loop doubling the index

~~~text
i = 1
while i < n:
    process(i)
    i = i * 2
~~~

After k iterations, i has value \(2^k\). The loop stops when \(2^k\geq n\), so:

\[
k\geq\log_2 n
\]

The number of iterations is \(O(\log n)\).

### 7.5. Loop halving the index

~~~text
i = n
while i > 1:
    process(i)
    i = floor(i / 2)
~~~

Each iteration reduces i by approximately half. The number of halvings to go from n down to 1 is \(O(\log n)\).

### 7.6. Nested loops with dependent bounds

~~~text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
~~~

The number of times the inner body runs is:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

It follows that:

\[
T(n)\in O(n^2)
\]

Counting via summation helps handle loops whose inner bound depends on the outer loop index.

## 8. Big-O, Omega, and Theta

Big-O describes an asymptotic upper bound. Two notations that commonly accompany it are Omega and Theta.

### 8.1. Omega notation: lower bound

We say:

\[
f(n)\in\Omega(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\leq c\,g(n)\leq f(n)
\quad\text{for all }n\geq n_0
\]

Omega tells us that f grows at least as fast as a constant multiple of g from some threshold onward.

### 8.2. Theta notation: tight bound

We say:

\[
f(n)\in\Theta(g(n))
\]

if there exist constants \(c_1,c_2>0\) and \(n_0\) such that:

\[
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\]

for all \(n\geq n_0\).

Equivalently, f belongs to both \(O(g(n))\) and \(\Omega(g(n))\). Theta describes the same growth order on both upper and lower bounds.

### 8.3. Distinguishing examples

For:

\[
f(n)=4n^2+3n+1
\]

we have:

\[
f(n)\in O(n^2),\qquad
f(n)\in\Omega(n^2)
\]

Hence:

\[
f(n)\in\Theta(n^2)
\]

However, \(f(n)\in O(n^3)\) is also true. The statement \(O(n^3)\) is merely a loose upper bound; it does not tell us the tight growth order of f.

### 8.4. Comparison table

| Notation | Bound type | Intuitive condition |
|---|---|---|
| \(O(g(n))\) | Upper bound | f does not exceed a multiple of g |
| \(\Omega(g(n))\) | Lower bound | f is no smaller than a multiple of g |
| \(\Theta(g(n))\) | Tight bound | f lies between two positive multiples of g |

These three notations should not be used interchangeably. A problem may ask to prove an O upper bound, an Omega lower bound, or a Theta tight bound.

## 9. Best, average, and worst cases

Big-O describes a cost function that has already been specified. It does not by itself determine whether that function is best-case, average-case, or worst-case.

For an algorithm, running time may depend on both the size n and the specific contents of the input. We can define:

- \(T_{\mathrm{best}}(n)\): minimum cost among inputs of size n.
- \(T_{\mathrm{worst}}(n)\): maximum cost among inputs of size n.
- \(T_{\mathrm{avg}}(n)\): expected cost under a stated input distribution.

Only then do we use Big-O to describe each function.

### 9.1. Linear search example

Find a value x in an array of n elements by scanning from the beginning:

~~~text
linearSearch(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

If x is at the first position, the algorithm needs only one comparison. If x is at the end or does not appear, the algorithm may need n comparisons.

Therefore:

\[
T_{\mathrm{best}}(n)\in O(1)
\]

and:

\[
T_{\mathrm{worst}}(n)\in O(n)
\]

For average-case analysis, one must assume a distribution of x's position and the probability that x does not appear. A single average result cannot be deduced without stating assumptions.

### 9.2. Worst-case bounds are often used for guarantees

When one needs to guarantee that an algorithm does not exceed a cost threshold for all inputs of size n, worst-case analysis is typically used. However, some problems require average expectation, or need a best-case bound to study special behavior.

When writing results, one should state clearly: "worst-case time is \(O(n)\)" or "average-case time is \(O(n)\)" if that is the function being analyzed.

## 10. Analyzing several complete code snippets

### 10.1. One pass and one nested loop

~~~text
countPairs(A):
    count = 0
    for i = 0 to n - 1:
        for j = i + 1 to n - 1:
            if A[i] != A[j]:
                count = count + 1
    return count
~~~

The number of index pairs examined is:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2
\]

Each pair requires a constant number of operations. Hence:

\[
T(n)\in O(n^2)
\]

### 10.2. Logarithmic loop inside a linear loop

~~~text
for i = 1 to n:
    j = 1
    while j < n:
        process(i, j)
        j = j * 2
~~~

The outer loop runs n times. Each time, j doubles, so the inner loop runs \(O(\log n)\) times. The total number of inner body executions is:

\[
n\cdot O(\log n)=O(n\log n)
\]

### 10.3. Loop increasing up to n with a fixed step

~~~text
for i = 0 to n - 1 step 3:
    process(i)
~~~

The loop runs approximately \(n/3\) times. Since 1/3 is a constant factor:

\[
T(n)\in O(n)
\]

### 10.4. Loop decreasing by a fixed step

~~~text
i = n
while i > 0:
    process(i)
    i = i - 3
~~~

Each iteration decreases i by 3. The number of iterations is approximately n/3, so the complexity is \(O(n)\).

### 10.5. Loop depending on stopping condition

~~~text
i = 1
while i * i < n:
    process(i)
    i = i + 1
~~~

The stopping condition occurs when i reaches roughly \(\sqrt n\). Therefore the number of iterations is \(O(\sqrt n)\).

When analyzing loops, do not look only at how variables are updated. One must solve the inequality describing the stopping condition to deduce the number of iterations in terms of n.

## 11. Common mistakes

**Interpreting Big-O as exact running time.** \(O(n)\) does not mean the program runs in exactly n seconds or exactly n operations. It only describes an asymptotic upper bound on the chosen cost function.

**Assuming Big-O is always the tightest bound.** If f belongs to \(O(n)\), f can also belong to \(O(n^2)\). The bound \(O(n^2)\) is true, though it may be overly loose.

**Omitting c and \(n_0\) in proofs.** The definition requires the existence of a positive constant c and a threshold \(n_0\). When a problem asks for a proof, one must exhibit them or reason clearly enough to determine them.

**Confusing Big-O with worst case.** Big-O is a type of bound; best, average, and worst are choices of cost function over inputs. Big-O can be applied to any of those three functions.

**Adding complexities of nested loops instead of multiplying iteration counts.** If an outer loop runs n times and each pass of the inner loop runs n times, the inner body executes \(n^2\) times.

**Multiplying complexities of sequential loops.** Two independent loops running sequentially, each n times, produce a sum of \(2n\), i.e., \(O(n)\), not \(O(n^2)\).

**Ignoring dependent inner loop bounds.** For an inner loop running i times on iteration i, one must compute the sum \(1+2+\cdots+n\), rather than looking only at the outer loop.

**Keeping a large coefficient and dropping a higher degree.** In \(1000n+2n^2\), the \(n^2\) term dominates when n is sufficiently large despite its smaller coefficient.

**Failing to specify input size.** If n is the number of elements but the algorithm processes integers with large bit lengths, the cost of arithmetic operations may no longer be constant in n. One must choose the size variable appropriate to the model.

**Ignoring computation model assumptions.** Analysis typically assumes primitive operations or array accesses have constant cost. For arbitrarily large integers, long strings, or I/O operations, an appropriate cost model is required.

**Treating different logarithm bases as changing the growth class.** For fixed bases greater than 1, logarithms differ only by a constant factor, so they share the same Big-O class.

**Applying Big-O to an unspecified function.** Before writing \(O(g(n))\), clarify whether you are considering operation count, memory, number of accesses, time, or another quantity.

## 12. Process for analyzing an asymptotic upper bound

When analyzing a function or code snippet, follow these steps:

1. **Identify the input size.** Choose n and specify whether n measures number of elements, bits, vertices, edges, or another quantity.
2. **Identify the cost to measure.** Choose number of operations, time, memory, or execution count of a basic operation.
3. **Formulate the cost function.** Count executions in terms of n; for conditional branches, specify the input case clearly.
4. **Simplify the function.** Use inequalities to drop constant factors and lower-order terms.
5. **Propose a bounding function g.** Choose a simple function that can bound f from above.
6. **Prove from the definition.** Exhibit c and \(n_0\) such that \(0\leq f(n)\leq c g(n)\) for all sufficiently large n.
7. **State the type of cost function.** Specify whether best, average, or worst case is being analyzed; this is a choice of cost function, independent of using O, Omega, or Theta bounds.
8. **Check tightness.** If you need to describe the exact growth order, also prove a lower bound to conclude Theta.

## 13. Self-check exercises

### Exercise 1: Prove a linear bound

Prove \(7n+9\in O(n)\).

**Answer:** For \(n\geq1\), \(9\leq9n\), so \(7n+9\leq16n\). Choose \(c=16\), \(n_0=1\).

### Exercise 2: Prove a quadratic bound

Prove \(2n^2+5n+4\in O(n^2)\).

**Answer:** For \(n\geq1\), \(n\leq n^2\) and \(1\leq n^2\). It follows that:

\[
2n^2+5n+4\leq2n^2+5n^2+4n^2=11n^2
\]

Choose \(c=11\), \(n_0=1\).

### Exercise 3: Choose an appropriate bound

Which Big-O class among the choices \(O(n)\), \(O(n^2)\), \(O(n^3)\) does the function \(f(n)=6n^3+20n^2+100\) belong to?

**Answer:** \(O(n^3)\) is the most appropriate bound among the choices. Since \(n^2\leq n^3\) and \(1\leq n^3\) for \(n\geq1\), we have \(f(n)\leq126n^3\).

### Exercise 4: Two sequential loops

A program has two sequential loops, each running n times, and the loop body has constant cost. What is the complexity?

**Answer:** Total iterations is \(n+n=2n\), so \(O(n)\).

### Exercise 5: Nested loops

A program has two nested loops, each running n times. The inner body has constant cost. What is the complexity?

**Answer:** The inner body runs \(n\cdot n=n^2\) times, so \(O(n^2)\).

### Exercise 6: Doubling loop

A variable starts at 1 and is doubled after each iteration until it reaches or exceeds n. Which class does the number of iterations belong to?

**Answer:** After k iterations, the variable equals \(2^k\). The stopping condition gives \(k\geq\log_2 n\), so the number of iterations is \(O(\log n)\).

### Exercise 7: Distinguish O and Theta

For \(f(n)=3n+2\), give an appropriate O bound and Theta conclusion.

**Answer:** \(f(n)\in O(n)\). At the same time, for \(n\geq1\), \(3n\leq3n+2\leq5n\), so \(f(n)\in\Theta(n)\).

### Exercise 8: Case analysis

Linear search on an array of n elements may stop immediately at the first element or have to traverse the entire array. What are the worst-case and best-case bounds?

**Answer:** Best case \(O(1)\); worst case \(O(n)\). An average-case bound requires additional assumptions about the distribution of the target element's position.

### Exercise 9: Loop bounded by square root

A variable i starts at 1, increases by 1 after each iteration, and loops while \(i^2<n\). What Big-O bound does the number of iterations have?

**Answer:** The loop stops when i reaches roughly \(\sqrt n\), so the number of iterations is \(O(\sqrt n)\).

## Conclusion

Big-O notation describes an asymptotic upper bound of a cost function: there exist a positive constant c and a threshold \(n_0\) such that \(f(n)\leq c g(n)\) for all sufficiently large n. To prove it, one must establish the inequality and exhibit the constants; in practice, we typically drop constant factors and lower-order terms to retain the dominant growth rate. Big-O differs from Omega, which is a lower bound, and Theta, which is a tight bound; Big-O itself also does not specify whether the algorithm is being analyzed in the best, average, or worst case. When applying it to code, clarify the input size, cost model, iteration counts, and how code blocks combine before drawing a conclusion.
