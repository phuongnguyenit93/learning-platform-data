# Polynomial, superpolynomial, exponential, and factorial growth

As input size increases, the running time and memory of algorithms can grow at very different rates. An algorithm requiring \(n^2\) operations usually handles large inputs much better than an algorithm requiring \(2^n\) operations. An algorithm that searches all permutations can grow even faster than an exponential function with a fixed base. Therefore, recognizing **growth rates** helps us predict scalability and choose a solution suited to the data scale.

This lesson belongs to the **Growth Rates** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Within the scope of this lesson, we focus on distinguishing polynomial, superpolynomial, exponential, and factorial functions, and then relating those growth classes to practical algorithms.

## Learning objectives

After this lesson, you will be able to:

- Identify polynomial functions and explain the meaning of a fixed polynomial degree.
- Distinguish superpolynomial growth from exponential growth.
- Explain the growth rate of \(c^n\) when \(c>1\) and of \(n!\).
- Use logarithms to compare the growth rates of two functions.
- Apply Stirling's formula to approximate factorials.
- Recognize growth classes in loops, subset enumeration, and permutation enumeration.
- Understand why growth rate is an important tool yet insufficient on its own to predict actual running time.

## 1. Growth rate and input size

Let \(n\) be the input size and \(T(n)\) be the number of operations or time cost under a chosen model of computation. In asymptotic analysis, we care about how \(T(n)\) changes as \(n\) grows large.

For example:

- A loop traversing each element may require \(T(n)=an+b\) operations.
- Two nested loops may require \(T(n)=an^2+bn+c\) operations.
- An algorithm trying all subsets may require a number of steps proportional to \(2^n\).
- An algorithm trying all ordering arrangements may require a number of steps proportional to \(n!\).

Constants and lower-order terms usually do not dominate the growth rate when \(n\) is sufficiently large. Therefore, we use asymptotic notation such as \(O\), \(\Omega\), and \(\Theta\) to describe upper bounds, lower bounds, and tight bounds.

Growth rate is only meaningful when \(n\) is clearly defined. For arrays, \(n\) is usually the number of elements; for graphs, both the number of vertices \(V\) and the number of edges \(E\) may be needed; for large integers, the number of bits in the representation may be needed. One should not compare two functions if the size variables in them carry different meanings.

## 2. Polynomial functions

A polynomial function in \(n\) has the form:

\[
P(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0
\]

where the coefficients \(a_i\) are constants and the degree \(k\) is a fixed non-negative integer. If the coefficient of \(n^k\) is nonzero and \(k\) is the highest degree, then:

\[
P(n)\in\Theta(n^k)
\]

Example:

\[
7n^3+4n^2+20n+9\in\Theta(n^3)
\]

When \(n\) is sufficiently large, the \(n^3\) term dominates the lower-order terms.

### Some common polynomial classes

| Growth rate | Example algorithm or operation |
| --- | --- |
| \(\Theta(1)\) | Accessing an array element by index in the RAM model |
| \(\Theta(\log n)\) | Binary search |
| \(\Theta(n)\) | Traversing an array |
| \(\Theta(n\log n)\) | Merge sort, heapsort |
| \(\Theta(n^2)\) | Examining all pairs of elements |
| \(\Theta(n^3)\) | Some basic matrix multiplication algorithms |

The functions \(n^k\) with fixed \(k\) are all polynomial. In complexity analysis, an algorithm whose running time is bounded by a polynomial in the input size is usually called a polynomial-time algorithm.

### The polynomial degree must be constant

The "fixed degree" condition is very important. The function \(n^{10}\) is polynomial because the exponent 10 does not depend on \(n\). However, the function:

\[
n^{\log n}
\]

is not a polynomial of fixed degree, because the exponent grows with \(n\). This function grows faster than every \(n^k\) with fixed \(k\).

### Polynomial does not mean always running fast

An \(O(n^{100})\) algorithm still has polynomial time by definition, yet is usually infeasible for large inputs. Conversely, an \(O(2^n)\) algorithm can run very fast for small \(n\). Polynomial classification is an important theoretical criterion, not a guarantee that every input size can be processed in practical time.

## 3. Superpolynomial functions

A function grows **superpolynomially** if it eventually exceeds every polynomial of fixed degree. This can be expressed by the condition: for every constant \(k>0\),

\[
\lim_{n\to\infty}\frac{f(n)}{n^k}=\infty
\]

In other words, there does not exist a fixed polynomial degree sufficient to upper-bound the growth rate of \(f(n)\) as \(n\) approaches infinity.

Superpolynomial is a broad concept. It includes functions that grow exponentially and factorially, but it also includes functions that grow faster than every polynomial while still growing slower than \(c^n\) for every fixed base \(c>1\).

### Example: \(n^{\log n}\)

We have:

\[
n^{\log_2 n}
=2^{(\log_2 n)^2}
\]

This function grows faster than \(n^k\) for every fixed \(k\), because the exponent \((\log_2 n)^2\) is larger than \(k\log_2 n\) when \(n\) is sufficiently large. However:

\[
(\log_2 n)^2=o(n)
\]

so \(n^{\log_2 n}=2^{o(n)}\), meaning it grows slower than \(c^n\) for every constant \(c>1\).

### Example: \(2^{\sqrt n}\)

For every fixed \(k\):

\[
\frac{2^{\sqrt n}}{n^k}\longrightarrow\infty
\]

because \(\sqrt n\) grows faster than \(\log n\). Yet \(\sqrt n=o(n)\), so \(2^{\sqrt n}\) is still sub-exponential in the sense of \(2^{o(n)}\).

These two examples show that "superpolynomial" and "exponential" should not be treated as mutually exclusive groups. Exponential is a special case of superpolynomial; and superpolynomial functions can grow slower than ordinary exponentials.

### Quasi-polynomial functions

A commonly encountered form is:

\[
n^{O((\log n)^c)}
\]

where \(c\) is a positive constant. When the exponent is a function of \(\log n\), the rate can exceed every polynomial yet stay smaller than the exponential \(2^{\Theta(n)}\) in standard cases. Algorithms with quasi-polynomial time appear in certain combinatorial problems and complexity theory.

## 4. Exponential functions

An exponential function in the input size usually has the form:

\[
T(n)=c^n
\]

with constant \(c>1\). A more general form is \(a^n\) multiplied by a polynomial, such as \(n^2 3^n\); the exponential component still dominates the growth rate.

### The base strongly affects the rate

For \(1<a<b\), we have:

\[
a^n=o(b^n)
\]

Because:

\[
\frac{a^n}{b^n}=\left(\frac{a}{b}\right)^n\longrightarrow0
\]

Therefore, \(3^n\) grows faster than \(2^n\), and \(2^n\) grows faster than \(1.5^n\). These functions all belong to the exponential group, yet differences in the base can create very large gaps at moderate sizes.

### Why do exponential functions grow faster than polynomials?

Consider \(n^k\) with fixed \(k\) and \(c>1\). Taking the logarithm:

\[
\ln\left(\frac{n^k}{c^n}\right)
=k\ln n-n\ln c
\]

As \(n\) increases, \(n\ln c\) grows linearly while \(\ln n\) grows slower than linearly. Therefore the expression approaches \(-\infty\), which implies:

\[
\lim_{n\to\infty}\frac{n^k}{c^n}=0
\]

Thus, any exponential function \(c^n\) with \(c>1\) eventually grows faster than every fixed-degree polynomial.

### Algorithms that commonly have exponential growth

**Enumerating all subsets:** a set with \(n\) elements has \(2^n\) subsets. If an algorithm processes each subset with polynomial cost, the total time usually has the form \(2^n\operatorname{poly}(n)\).

~~~text
FOR-EACH-SUBSET(A):
    for each subset S of A:
        process(S)
~~~

**Branching recursion:** if each call spawns two recursive calls with size reduced by one unit and the non-recursive cost is constant, the relation:

\[
T(n)=2T(n-1)+O(1)
\]

has the solution \(T(n)=\Theta(2^n)\) with an appropriate base case.

Exponential functions commonly appear in brute-force search, state-space search, and some exact algorithms for combinatorial problems. This does not mean the algorithm is useless: for small inputs it may be usable; for large inputs, one needs to shrink the search space, exploit structure, or use dynamic programming, branch and bound, approximation algorithms, or heuristics depending on requirements.

## 5. Factorial growth

The factorial of a non-negative integer \(n\) is defined as:

\[
n!=1\cdot2\cdot3\cdots n
\]

with \(0!=1\). The factorial counts the number of permutations of \(n\) distinct elements. Therefore, an algorithm that searches all permutations usually has \(n!\) cases to examine.

### Factorial grows faster than fixed-base exponentials

For every constant \(c>1\):

\[
\frac{n!}{c^n}\longrightarrow\infty
\]

Intuitively, in the product \(1\cdot2\cdots n\), more and more factors are greater than \(c\). This can be seen more clearly via Stirling's formula in the next section. Thus, \(n!\) grows faster than \(c^n\) for every fixed base \(c\).

### Stirling's formula

When \(n\) is large, the factorial has the approximation:

\[
n!\sim\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

Here the symbol \(\sim\) means that the ratio between the two sides approaches 1 as \(n\) approaches infinity.

Taking the logarithm:

\[
\ln(n!)=n\ln n-n+O(\ln n)
\]

Therefore:

\[
\log_2(n!)=\Theta(n\log n)
\]

and it can be written as:

\[
n!=2^{\Theta(n\log n)}
\]

This is a rate larger than \(c^n=2^{\Theta(n)}\) for every fixed \(c>1\). For this reason, factorial growth is sometimes called super-exponential relative to exponentials with a fixed base.

### Example: permutation enumeration

~~~text
FOR-EACH-PERMUTATION(A):
    for each permutation P of A:
        process(P)
~~~

There are \(n!\) permutations of \(n\) distinct elements. If processing each permutation takes \(O(n)\), the total time is \(O(n\cdot n!)\). The polynomial factor \(n\) does not change the factorial growth group:

\[
n\cdot n!=2^{\Theta(n\log n)}
\]

Algorithms of this form are usually suitable only for very small sizes or when most search branches can be pruned.

## 6. Comparing the growth groups

For constants \(k>0\) and \(c>1\), a commonly seen growth order is:

\[
\log n
\prec n^k
\prec n^{\log n}
\prec c^n
\prec n!
\prec n^n
\]

The symbol \(\prec\) here means the function on the left is \(o\) of the function on the right under the stated conditions. This order illustrates typical representatives; specific functions still need to be compared according to definitions and assumptions.

| Group | Representative function | Characteristics |
| --- | --- | --- |
| Polynomial | \(n^k\), fixed \(k\) | Growth degree is constant |
| Sub-exponential superpolynomial | \(n^{\log n}\), \(2^{\sqrt n}\) | Faster than every polynomial, slower than fixed \(c^n\) |
| Exponential | \(c^n\), \(c>1\) | Exponent is linearly proportional to \(n\) |
| Factorial | \(n!\) | Counts permutations; faster than every fixed \(c^n\) |
| Variable-base power | \(n^n\) | Grows faster than \(n!\) |

Some important distinctions:

- Every function \(c^n\) with \(c>1\) is superpolynomial.
- Not every superpolynomial function is an exponential of the form \(c^n\).
- Factorial grows faster than every exponential with a fixed base.
- "Polynomial" in time classification usually requires a degree that does not depend on the input size.

## 7. Using logarithms to compare growth rates

Logarithms turn products into sums and powers into multiplication, making them very useful when comparing large functions.

If \(f(n)>0\) and \(g(n)>0\), one can compare:

\[
\ln f(n)\quad\text{and}\quad\ln g(n)
\]

Because the logarithm is an increasing function, the ordering between the two values is preserved. In particular, to see whether \(f(n)\) is asymptotically smaller than \(g(n)\), examine:

\[
\ln\frac{f(n)}{g(n)}
=\ln f(n)-\ln g(n)
\]

If the expression approaches \(-\infty\), then \(f(n)=o(g(n))\). If it approaches \(+\infty\), then \(g(n)=o(f(n))\).

### Example: polynomial versus exponential

For \(f(n)=n^4\) and \(g(n)=2^n\):

\[
\ln\frac{n^4}{2^n}
=4\ln n-n\ln2
\longrightarrow-\infty
\]

It follows that:

\[
n^4=o(2^n)
\]

### Example: exponential versus factorial

Using Stirling's approximation:

\[
\ln\frac{c^n}{n!}
=n\ln c-\left(n\ln n-n+O(\ln n)\right)
\]

The \(-n\ln n\) term dominates, so the expression approaches \(-\infty\). Therefore:

\[
c^n=o(n!)
\]

for every fixed \(c>1\).

## 8. Impact on scalability

Growth rate helps estimate what happens when the input grows. If the size increases from \(n\) to \(2n\), typical classes change approximately as follows:

| Cost function | Ratio between cost at \(2n\) and at \(n\) |
| --- | --- |
| \(n\) | \(2\) |
| \(n^2\) | \(4\) |
| \(n^3\) | \(8\) |
| \(2^n\) | \(2^n\) |
| \(n!\) | \((n+1)(n+2)\cdots(2n)\) |

For \(2^n\), doubling the input size increases the number of cases from \(2^n\) to \(2^{2n}=4^n\), which is a factor of \(2^n\). For factorial:

\[
\frac{(2n)!}{n!}=(n+1)(n+2)\cdots(2n)
\]

this ratio also grows very rapidly with \(n\).

That is why polynomial algorithms usually scale better than exponential or factorial algorithms. However, feasibility also depends on the polynomial degree, constants, memory, data structures, hardware, and the application's time limits.

### Scale examples

Number of subsets of an \(n\)-element set:

- \(n=10\): \(2^{10}=1,024\) subsets.
- \(n=20\): \(2^{20}\) is approximately one million subsets.
- \(n=30\): \(2^{30}\) exceeds one billion subsets.

Number of permutations:

- \(5!=120\).
- \(10!=3,628,800\).
- \(15!\) already exceeds one trillion.

These numbers show why brute-force subset enumeration and permutation search quickly become expensive. These calculations only count the number of cases; if each case also requires many operations or memory, the total cost will be higher.

## 9. Connection to algorithm paradigms

### Polynomial algorithms

Efficient comparison sorting algorithms such as merge sort run in \(O(n\log n)\) time. Some graph algorithms run in \(O(V+E)\) or \(O((V+E)\log V)\) time. These algorithms can usually handle substantially larger inputs than brute force, depending on resource limits.

### Exponential algorithms

Dynamic programming on subsets, state-space search, or brute force can run in \(O(2^n\operatorname{poly}(n))\) time. Despite exponential growth, they remain useful when \(n\) is small, when an exact solution is required, or when the number of states can be drastically reduced.

### Factorial algorithms

Algorithms that iterate through all permutations usually take time at least proportional to \(n!\) if every ordering truly has to be generated and processed. They are typically suitable for small problem sizes, testing, or serving as baselines for approximation algorithms and heuristics.

### Special structure can change how a problem is solved

A problem with a combinatorial formulation does not necessarily have to be solved by enumerating every possibility. There may exist a greedy algorithm, dynamic programming, branch and bound, an approximation algorithm, or a data structure exploiting special properties to reduce running time. The rate of one brute-force approach does not prove that every solution is slow; concluding anything about the hardness of a problem requires a lower bound or an appropriate complexity argument.

## 10. Common pitfalls

- **Calling every fast-growing function exponential:** \(n^{\log n}\) is superpolynomial yet grows slower than \(c^n\) for every fixed \(c>1\).
- **Assuming every superpolynomial function has the form \(c^n\):** superpolynomial is a broader class.
- **Treating \(n^{\log n}\) as polynomial:** the exponent is not fixed, so this is not a polynomial under the standard definition.
- **Confusing \(n!\) with \(c^n\):** factorial grows faster than every fixed exponential base.
- **Ignoring the base:** \(3^n\) and \(2^n\) are both exponential, yet differ hugely as \(n\) grows.
- **Assuming polynomial is always practical:** a very high degree or large constants can still make an algorithm unusable.
- **Inferring problem hardness from one algorithm:** a \(2^n\) algorithm only gives an upper bound for that approach; a lower bound is needed to speak about all algorithms.
- **Comparing with an unclear input size:** number of elements, number of bits, and number of vertices are different quantities.
- **Omitting the processing cost per case:** iterating through \(2^n\) states with \(O(n)\) operations per state has a total cost of \(O(n2^n)\), not merely \(O(2^n)\) when full cost is counted.

## 11. Procedure for classifying a cost function

Given an expression \(T(n)\), proceed as follows:

1. Identify what size \(n\) represents and the assumptions about the input.
2. Simplify the expression, dropping constants and lower-order terms when finding the asymptotic growth rate.
3. Check whether the expression is bounded by \(n^k\) for some fixed \(k\).
4. If not polynomial, check for sub-exponential superpolynomial forms, such as \(n^{\log n}\) or \(2^{\sqrt n}\).
5. If it has the form \(c^n\) with fixed \(c>1\), identify exponential growth.
6. If \(n!\) appears, use Stirling's formula to compare it with exponentials and other functions.
7. Use logarithms or the ratio \(f(n)/g(n)\) to prove the growth relationship.
8. State clearly which algorithm, which case, and which resource the conclusion applies to.
9. Combine theoretical analysis with benchmarks if a deployment decision is needed.

## Conclusion

Polynomial functions have a fixed degree; superpolynomial functions grow faster than every fixed polynomial; exponential functions \(c^n\) with \(c>1\) are a case of superpolynomial growth; and \(n!\) grows faster than every exponential with a fixed base. Stirling's formula shows that \(\log(n!)=\Theta(n\log n)\), so \(n!=2^{\Theta(n\log n)}\).

Classifying growth rates helps predict scalability as input size increases. However, it does not replace properly defining input size, the cost model, correctness, and practical limits. A complete evaluation needs to distinguish an algorithm's bound from the hardness of the problem, while also taking into account constants, memory, I/O, and measurement results on the target environment.
