# Factorials, binomial coefficients, and Stirling's approximation

In algorithm analysis, many counting formulas contain factorials and binomial coefficients. Factorials appear when counting the number of ways to arrange \(n\) elements, whereas binomial coefficients appear when choosing \(k\) elements from \(n\) elements or counting the number of ways an algorithm can choose branches. These expressions grow very quickly, so mathematical tools are needed to estimate their size, compare growth rates, and analyze the number of bits required for storage.

Stirling's approximation is an important tool for turning a factorial into an expression that is easier to analyze. Combined with the properties of binomial coefficients, it helps prove lower bounds of algorithms, estimate the number of states, analyze probabilities, and understand why some brute-force algorithms are only feasible for small inputs.

This lesson belongs to the **Mathematical Tools** chapter of the course on analyzing the correctness, time, and memory of algorithms. After this lesson, learners can:

- Define and use factorials in counting problems.
- Use the formula, symmetry property, and Pascal's identity for binomial coefficients.
- Apply Stirling's approximation to estimate factorials and binomial coefficients when \(n\) is large.
- Convert factorial expressions to logarithms to compare growth rates and estimate the number of bits.
- Relate these tools to the number of permutations, number of subsets, search trees, and lower bounds of algorithms.
- Distinguish the number of arithmetic operations from the cost of processing integers with large bit lengths.

## 1. Factorials and combinatorial meaning

For a non-negative integer \(n\), the factorial of \(n\), denoted \(n!\), is defined as:

\[
n!=
\begin{cases}
1, & n=0,\\
n(n-1)(n-2)\cdots 2\cdot1, & n\geq1.
\end{cases}
\]

The convention \(0!=1\) is very important in combinatorial formulas. It expresses that there is exactly one way to arrange the empty set and one way to choose an empty subset from the empty set.

The factorial also satisfies the recurrence:

\[
n!=n\cdot(n-1)!,\qquad n\geq1
\]

Example:

\[
4!=4\cdot3\cdot2\cdot1=24
\]

If there are \(n\) distinct elements and we need to arrange all of them in a row, the first position has \(n\) choices, the second position has \(n-1\) choices left, and so on. By the multiplication rule, the number of permutations is:

\[
P(n)=n(n-1)\cdots1=n!
\]

Therefore, an algorithm that tries all permutations of \(n\) elements has \(n!\) cases to examine. If each case takes constant time, the enumeration alone takes \(\Theta(n!)\) time; if processing each permutation also takes time depending on \(n\), we must multiply by the cost for one case. This is a very fast growth rate: adding one new element increases the number of permutations from \(n!\) to \((n+1)!=(n+1)n!\), i.e., multiplying by a factor of \(n+1\).

### 1.1. How fast does the factorial grow?

Some initial values:

| \(n\) | \(n!\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 7 | 5,040 |
| 8 | 40,320 |
| 10 | 3,628,800 |

The initial values may look small, but each step multiplies by an increasing number. The factorial grows faster than every polynomial \(n^c\) with fixed \(c\), and eventually also grows faster than every exponential function \(a^n\) with a fixed base \(a>1\). Therefore, algorithms with \(O(n!)\) time are usually only suitable for very small inputs, unless there is special structure that eliminates most cases.

One should not rely solely on a few small values to judge growth rates. Asymptotic inequalities and approximations provide a reliable way to compare when \(n\) is large.

## 2. Binomial coefficients

The binomial coefficient \(\binom{n}{k}\), read as “n choose k”, is the number of ways to choose a subset of \(k\) elements from a set of \(n\) distinct elements, when selection order does not matter.

For \(0\leq k\leq n\):

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}
\]

If \(k<0\) or \(k>n\), we adopt the convention \(\binom{n}{k}=0\). The formula can be understood as follows: arranging all \(n\) elements produces \(n!\) orderings; for the same set of \(k\) chosen elements, there are \(k!\) ways to reorder within the chosen group and \((n-k)!\) ways to reorder within the remaining group without creating a new selection. Hence we must divide by \(k!(n-k)!\).

For example, choosing 2 people from 5 people:

\[
\binom{5}{2}=\frac{5!}{2!\,3!}
=\frac{120}{2\cdot6}=10
\]

There are 10 different pairs. The pair An–Binh and Binh–An are the same choice, so order does not create a new outcome.

### 2.1. Important properties

**Row boundaries.**

\[
\binom{n}{0}=\binom{n}{n}=1
\]

There is exactly one way to choose no elements and one way to choose all elements.

**Symmetry.**

\[
\binom{n}{k}=\binom{n}{n-k}
\]

Choosing \(k\) elements is equivalent to deciding which \(n-k\) elements are not chosen. This property is useful when \(k\) is close to \(n\): we can replace \(k\) with \(\min(k,n-k)\) to reduce the number of computation steps.

**Pascal's identity.**

\[
\binom{n}{k}
=\binom{n-1}{k-1}+\binom{n-1}{k}
\]

To prove this, pick a special element. Every \(k\)-element subset either contains that element or does not contain it. The case that contains it requires choosing \(k-1\) more elements from the remaining \(n-1\) elements; the case that does not contain it requires choosing all \(k\) elements from the \(n-1\) elements. The two cases are disjoint and cover all choices.

**Sum of a row.**

\[
\sum_{k=0}^{n}\binom{n}{k}=2^n
\]

Each element in an \(n\)-element set has two independent choices: belonging or not belonging to a subset. Hence there are \(2^n\) subsets. The formula can also be derived from the binomial expansion:

\[
(1+1)^n=\sum_{k=0}^{n}\binom{n}{k}=2^n
\]

This sum is the basis for estimating the number of subsets and the number of states in subset-enumeration algorithms.

### 2.2. Largest binomial coefficient

From Pascal's identity or by examining the ratio of two consecutive coefficients:

\[
\frac{\binom{n}{k+1}}{\binom{n}{k}}
=\frac{n-k}{k+1}
\]

we see that the coefficients increase while \(k\) is below the middle of the row and decrease past the middle. Therefore, the largest coefficient lies in the middle:

- If \(n\) is even, the largest coefficient is \(\binom{n}{n/2}\).
- If \(n\) is odd, there are two equal largest coefficients at \(k=(n-1)/2\) and \(k=(n+1)/2\).

Since the sum of the entire row equals \(2^n\) and there are \(n+1\) non-negative terms, we have the bound:

\[
\binom{n}{k}\leq 2^n
\]

This is a simple bound, not the tightest one for the middle coefficient, but it is sufficient to deduce that the number of bits of a binomial coefficient does not exceed \(n+1\) bits.

## 3. Computing factorials and binomial coefficients

Mathematical formulas do not automatically determine the implementation. When computing exact values programmatically, we must choose an algorithm suited to the number size and data type limits.

### 3.1. Computing factorials with a loop

~~~text
Factorial(n):
    result = 1
    for i = 2 to n:
        result = result * i
    return result
~~~

The loop performs \(n-1\) multiplications when \(n\geq1\), so it has \(O(n)\) arithmetic multiplications under the model that counts each multiplication as one unit. The algorithm uses a fixed number of auxiliary variables, so it requires \(O(1)\) auxiliary integers if we ignore the number of bits that the integers occupy.

For \(n=0\) or \(n=1\), the result is still 1 and the loop needs no multiplications. The convention of initializing the result to 1 handles these two cases properly.

### 3.2. Computing binomial coefficients with dynamic programming

Pascal's identity allows computing part of Pascal's triangle:

~~~text
BinomialRow(n):
    for k = 0 to n:
        C[k] = 0
    C[0] = 1
    for i = 1 to n:
        for k = i downto 1:
            C[k] = C[k] + C[k - 1]
    return C
~~~

The inner loop runs in descending order so that the value at position \(C[k-1]\) still belongs to the previous row before updating. If it ran in ascending order, the newly updated value could be reused within the same row and produce an incorrect result.

The algorithm builds the entire \(n\)-th row using \(\Theta(n^2)\) arithmetic additions and \(O(n)\) cells to store coefficients. If only a single coefficient \(\binom{n}{k}\) is needed, we can build a two-dimensional table with \(O(nk)\) additions or use a one-dimensional array keeping only up to index \(k\), which still requires \(O(nk)\) additions but uses only \(O(k)\) memory cells. By symmetry, we can replace \(k\) with \(\min(k,n-k)\).

### 3.3. Computing via the multiplicative formula

A binomial coefficient can be computed using the formula:

\[
\binom{n}{k}
=\prod_{i=1}^{k}\frac{n-k+i}{i}
\]

We should use \(k'=\min(k,n-k)\) to reduce the number of steps. The sequential calculation can be written as:

~~~text
Binomial(n, k):
    k = min(k, n - k)
    result = 1
    for i = 1 to k:
        result = result * (n - k + i) / i
    return result
~~~

In exact integer arithmetic, the division at each step of this update formula yields an integer result. However, in implementation, multiplying before dividing can create intermediate numbers larger than the final result; fixed-width integer types may overflow before division takes place. One can use big integers or reduce factors by their greatest common divisor before multiplying.

Another method is to use the recurrence:

\[
\binom{n}{k}
=\binom{n}{k-1}\frac{n-k+1}{k}
\]

with exact divisions at each step. Whichever approach is chosen, check the domain \(0\leq k\leq n\) and define the result for out-of-range inputs if the program interface allows them.

## 4. Stirling's approximation

When \(n\) is large, computing \(n!\) directly produces a very large number. Stirling's approximation allows replacing the factorial with an expression containing powers and a square root:

\[
n!\sim\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

The notation \(a_n\sim b_n\) means:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}=1
\]

In other words, the ratio between the factorial and the approximating expression approaches 1 as \(n\) increases. The formula does not claim the two values are equal for finite \(n\).

A commonly used form with error control is:

\[
n!=\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\left(1+O\left(\frac{1}{n}\right)\right)
\]

Because the relative error decreases on the order of \(1/n\), the approximation becomes increasingly tight as \(n\) grows. When only the order of growth is needed, the compact form can be used:

\[
n!=\Theta\left(\sqrt{n}\left(\frac{n}{e}\right)^n\right)
\]

### 4.1. Logarithmic form of Stirling's approximation

Taking the natural logarithm of both sides:

\[
\ln(n!)=
n\ln n-n+\frac{1}{2}\ln(2\pi n)
+O\left(\frac{1}{n}\right)
\]

If only considering the main terms:

\[
\ln(n!)=n\ln n-n+O(\ln n)
\]

Converting to base-2 logarithm:

\[
\log_2(n!)=
n\log_2 n-n\log_2 e
+\frac{1}{2}\log_2(2\pi n)
+O\left(\frac{1}{n}\right)
\]

The logarithmic form is very useful because logarithms turn products into sums:

\[
\ln(n!)=\sum_{i=1}^{n}\ln i
\]

We can compute the logarithm of a factorial without creating a huge \(n!\) value. This is a practical way to compare factorials, compute very small probabilities, or check whether a result exceeds the range of machine integers.

### 4.2. Example of using Stirling's approximation

Suppose an algorithm enumerates all permutations of \(n\) elements. The number of cases is \(n!\). Using Stirling's approximation:

\[
n!\approx\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

The dominant part is \((n/e)^n\), while the square root is a slower factor. Thus, the number of cases grows factorially, exceeding every fixed-base exponential function when \(n\) is sufficiently large.

If we only want to know the number of bits needed to represent \(n!\), we use:

\[
\operatorname{bits}(n!)=
\lfloor\log_2(n!)\rfloor+1
=\Theta(n\log n)
\]

This is an important result: just the result of the factorial calculation itself requires a number of bits growing as \(n\log n\). Therefore, one cannot assume a factorial integer always fits in a fixed machine word when \(n\) grows without bound.

## 5. Approximating binomial coefficients with Stirling's formula

Substituting Stirling's formula into:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}
\]

and assuming both \(k\) and \(n-k\) grow, we obtain the approximation:

\[
\binom{n}{k}\approx
\frac{1}{\sqrt{2\pi}}
\sqrt{\frac{n}{k(n-k)}}
\frac{n^n}{k^k(n-k)^{n-k}}
\]

Let \(p=k/n\), with \(0<p<1\). Then:

\[
\binom{n}{pn}\approx
\frac{1}{\sqrt{2\pi n p(1-p)}}
\cdot
\frac{1}{p^{pn}(1-p)^{n(1-p)}}
\]

A more compact way to write this uses the binary entropy function:

\[
H(p)=-p\ln p-(1-p)\ln(1-p)
\]

When \(p\) is fixed in the interval \((0,1)\) and \(k=pn\) is an integer:

\[
\binom{n}{pn}\approx
\frac{e^{nH(p)}}{\sqrt{2\pi n p(1-p)}}
\]

This approximation shows that the binomial coefficient has an exponential growth rate in \(n\) when a fixed ratio \(p\) lies inside the interval \((0,1)\). The pre-exponential factor acts as a correction on the order of \(1/\sqrt n\).

### 5.1. The middle coefficient of a row

When \(n=2m\), the largest coefficient is:

\[
\binom{2m}{m}
=\frac{(2m)!}{(m!)^2}
\]

Applying Stirling's approximation:

\[
\binom{2m}{m}
\sim\frac{4^m}{\sqrt{\pi m}}
\]

If written in terms of \(n=2m\):

\[
\binom{n}{n/2}
\sim 2^n\sqrt{\frac{2}{\pi n}}
\]

Therefore, the largest binomial coefficient is on the order of \(2^n/\sqrt n\). It is smaller than the row sum \(2^n\) by a square-root factor, yet still grows exponentially.

### 5.2. Example: probability of number of heads

Flip a fair coin \(n\) times. There are \(2^n\) equally likely outcome sequences. The number of sequences with exactly \(k\) heads is \(\binom{n}{k}\). Therefore:

\[
P(X=k)=\frac{\binom{n}{k}}{2^n}
\]

With \(n=2m\) and \(k=m\), the probability of getting exactly half heads is approximately:

\[
P(X=m)
=\frac{\binom{2m}{m}}{2^{2m}}
\sim\frac{1}{\sqrt{\pi m}}
\]

In terms of \(n\), the expression is equivalent to \(\sqrt{2/(\pi n)}\). This result shows that the exact probability at a central value decreases as \(1/\sqrt n\), even though the number of ways to produce the central outcome is very large. The sum of probabilities over all values of \(k\) still equals 1.

## 6. Factorials, binomial coefficients, and bit count

In a simple RAM model, an integer addition or multiplication within a single machine word is usually counted as \(O(1)\). However, \(n!\) and binomial coefficients can far exceed the range of a single machine word. When exact computation is required, the bit length of intermediate numbers must be considered.

### 6.1. Bit count of a factorial

The bit length of a positive integer \(x\) is:

\[
\operatorname{bits}(x)=\lfloor\log_2 x\rfloor+1
\]

From Stirling's approximation:

\[
\log_2(n!)=n\log_2 n-n\log_2 e+O(\log n)
\]

therefore:

\[
\operatorname{bits}(n!)=\Theta(n\log n)
\]

This result means that the space required to store an exact factorial grows faster than linearly in the input \(n\). If fixed-width integers are used, the calculation will overflow when \(n\) exceeds a threshold depending on the numeric type.

### 6.2. Bit count of a binomial coefficient

Since:

\[
1\leq\binom{n}{k}\leq2^n
\]

for \(0\leq k\leq n\), the bit count of a binomial coefficient does not exceed \(n+1\). For the middle coefficient of a row, Stirling's approximation shows the value is on the order of \(2^n/\sqrt n\), so the bit count is \(\Theta(n)\).

This differs from factorials: \(n!\) requires \(\Theta(n\log n)\) bits, whereas a binomial coefficient in the \(n\)-th row requires at most \(O(n)\) bits.

### 6.3. Why is the number of multiplications not the entire cost?

The iterative algorithm computing \(n!\) has \(n-1\) arithmetic multiplications. That is the operation count in the unit-cost model. However, the operands and results grow larger with each step. Multiplying two \(b\)-bit numbers does not necessarily have constant cost; the cost depends on the multiplication algorithm and the bit lengths of the two operands.

Therefore, when analyzing precisely:

- One can report the number of arithmetic operations under a word-RAM model with clearly stated bounds.
- If integers have lengths growing with \(n\), a bit-complexity model should be used.
- One must account for the bit length of intermediate numbers, multiplications, divisions, and large memory allocation costs.

Similarly, computing binomial coefficients via dynamic programming with \(O(nk)\) arithmetic additions does not mean the total bit cost is also \(O(nk)\). The numbers being added can be up to \(O(n)\) bits long. Adding multi-bit integers takes time depending on that length.

## 7. Applications in algorithm analysis

### 7.1. Lower bound for comparison-based sorting

An algorithm that sorts \(n\) distinct elements must distinguish \(n!\) possible input orderings. In the comparison decision tree model, each comparison has at most two outcomes. A tree of height \(h\) has at most \(2^h\) leaves. To have at least \(n!\) leaves:

\[
2^h\geq n!
\]

Taking the logarithm:

\[
h\geq\log_2(n!)
\]

By Stirling's approximation:

\[
\log_2(n!)=\Theta(n\log n)
\]

Therefore, every comparison-based sorting algorithm requires \(\Omega(n\log n)\) comparisons in the worst case. This is a lower bound of the comparison model; algorithms exploiting value ranges or special structures may use a different model.

### 7.2. Enumerating subsets

A set of \(n\) elements has \(2^n\) subsets. If an algorithm needs to list every subset explicitly, the number of outputs alone is \(2^n\). If each subset must be output in full, the total output size can be even larger because each subset contains various numbers of elements.

Binomial coefficients tell us how many subsets have a fixed size \(k\). If an algorithm only examines subsets of exactly \(k\) elements, the number of cases is \(\binom{n}{k}\), which is usually smaller than \(2^n\), but can still grow exponentially when \(k\) is near the middle of the row.

### 7.3. State spaces and probability

Binomial coefficients often appear when counting the number of ways to choose positions, numbers of successes, or states with the same number of selected components. In probabilistic analysis, they are a component of the binomial distribution. In algorithms, they help estimate the number of states to explore or the number of branches at the same depth.

When the state space is very large, Stirling's approximation and logarithms help approximate probabilities, entropy, or bits of information without having to generate all states.

## 8. Comparing factorials with other growth rates

Some commonly encountered growth-rate classes:

\[
1,\quad \log n,\quad n,\quad n\log n,\quad
n^2,\quad 2^n,\quad n!
\]

For sufficiently large \(n\), the ascending order of the classes above is as written. The factorial eventually surpasses every fixed-base exponential function. This can be seen directly from the ratio:

\[
\frac{(n+1)!}{n!}=n+1
\]

Whereas the ratio between two consecutive values of \(a^n\) is always \(a\), the ratio for the factorial grows without bound. This explains why the number of permutations grows faster than \(2^n\) when \(n\) is sufficiently large.

Asymptotic ordering should not be taken as an exact prediction for all small sizes. Constant factors, implementation overhead, and memory limits can make an algorithm of lower asymptotic order run slower on small inputs. Asymptotic notation describes the trend as size grows.

## 9. Using logarithms to avoid overly large numbers

Suppose we need to compare two expressions containing factorials, such as:

\[
A=\frac{n!}{a!\,b!},\qquad
B=\frac{r!}{c!\,d!}
\]

Instead of computing the factorials directly, we can compare their logarithms:

\[
\ln A=\ln(n!)-\ln(a!)-\ln(b!)
\]

\[
\ln B=\ln(r!)-\ln(c!)-\ln(d!)
\]

Because the logarithm function is strictly increasing, \(A>B\) if and only if \(\ln A>\ln B\). One can compute \(\ln(n!)\) using the sum \(\sum_{i=1}^{n}\ln i\) or use Stirling's approximation if only an approximation is needed.

When using floating-point numbers, subtracting nearly equal logarithms can lose relative precision. If an exact result is needed or the two values are very close, one should use big integers, high-precision arithmetic, or an exact fraction comparison method.

Logarithms also help estimate the number of bits. If a result has approximate value \(x\), the number of bits needed to store it is roughly \(\log_2 x\). We do not need to construct the entire number \(x\) just to know the scale of memory required.

## 10. Common mistakes

- **Forgetting the convention \(0!=1\).** This breaks combinatorial formulas at the boundaries.
- **Confusing permutations with combinations.** Permutations care about order, whereas combinations only care about the set of chosen elements.
- **Forgetting the condition \(0\leq k\leq n\).** The binomial coefficient formula only applies within this domain unless the definition has been extended.
- **Computing \(\binom{n}{k}\) with a larger \(k\) than necessary.** Use symmetry to replace \(k\) with \(\min(k,n-k)\).
- **Treating Stirling's approximation as an exact equality.** It is an asymptotic approximation; the relative error decreases as \(n\) grows.
- **Omitting the square-root factor in the approximation.** When tight bounds or near-exact probabilities are needed, the \(\sqrt{2\pi n}\) term matters.
- **Directly computing very large factorials just for comparison.** Logarithms are usually sufficient to compare scales and avoid overflow.
- **Counting multiplications while ignoring bit length.** With big integers, a multiplication can take more than one unit of time.
- **Inferring a fast algorithm solely from a closed-form formula.** A short expression like \(n!\) still represents a number of enormous size; one must distinguish the costs of computing, storing, and outputting the value.

## 11. Procedure for applying in analysis

When encountering factorial or binomial coefficient expressions, perform these steps:

1. Identify the counting meaning: arranging, choosing elements, choosing positions, or counting states.
2. Check the value domain and boundary cases such as \(n=0\), \(k=0\), \(k=n\).
3. Use symmetry or Pascal's identity to simplify the expression if appropriate.
4. If \(n\) is large, use Stirling's approximation to estimate the growth rate or take logarithms to avoid generating huge numbers.
5. If the result is computed exactly, estimate the bit count and choose a sufficiently large numeric type.
6. State clearly whether arithmetic operations or bit operations are being counted.
7. Convert the result into the asymptotic bound suited to the question: \(O\), \(\Omega\), or \(\Theta\).

## 12. Practice exercises

**Exercise 1.** An algorithm enumerates all arrangements of 6 distinct elements. How many cases need to be examined? If increased to 7 elements, by what factor does the number of cases increase?

**Suggested answer:** With 6 elements there are \(6!=720\) permutations. With 7 elements there are \(7!=5,040\) permutations. The number of cases increases by a factor of \(7!/6!=7\).

**Exercise 2.** How many ways are there to choose 3 elements from 8 distinct elements? Use symmetry to rewrite the binomial coefficient with a smaller index.

**Suggested answer:**

\[
\binom{8}{3}=\binom{8}{8-3}
=\binom{8}{5}
=\frac{8\cdot7\cdot6}{3\cdot2\cdot1}=56
\]

**Exercise 3.** Use Stirling's approximation to state the growth order of the number of bits needed to store \(n!\).

**Suggested answer:** From \(\ln(n!)=n\ln n-n+O(\ln n)\), converting to base-2 logarithm gives \(\log_2(n!)=\Theta(n\log n)\). The number of bits is \(\lfloor\log_2(n!)\rfloor+1\), so it is also in \(\Theta(n\log n)\).

**Exercise 4.** Why is the number of additions to build one row of Pascal's triangle insufficient to fully describe the running time when \(n\) is large?

**Suggested answer:** The number of arithmetic additions can be \(O(n^2)\) if building the entire row by updating previous elements. However, the coefficients in the middle of the row can require \(\Theta(n)\) bits. An addition of such long integers has a cost depending on the number of bits; it must be analyzed under the bit model rather than treating every addition as \(O(1)\).

## Conclusion

Factorials count the number of arrangements and grow very rapidly; binomial coefficients count the number of ways to choose, possess symmetry, Pascal's identity, and a row sum equal to \(2^n\). Stirling's approximation turns large factorials into expressions that are easy to analyze, while also enabling calculation of logarithms and required storage bits. In algorithm analysis, these tools support proving lower bounds for sorting, estimating state spaces, and evaluating brute-force algorithms. When computing exact large values, one must account for bit costs and potential overflow rather than merely counting arithmetic operations.
