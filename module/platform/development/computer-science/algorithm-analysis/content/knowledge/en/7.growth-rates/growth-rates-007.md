# Functions incomparable under a single asymptotic ordering

## Functions incomparable under a single asymptotic ordering

When learning algorithm analysis, we commonly sort functions by growth rate: constant, logarithmic, linear, polynomial, exponential, and factorial. For these familiar functions, we usually find a clear growth ordering. For instance, \(n\log n\) grows slower than \(n^2\), and \(n^2\) grows slower than \(2^n\).

However, not every pair of functions can be placed into a single asymptotic ordering. There exist functions where each function is larger than the other on different input sequences, and that dominance repeats at arbitrarily large sizes. In that case, neither function is an asymptotic upper bound of the other. We call them **asymptotically incomparable under Big-O** (asymptotically incomparable).

Understanding this phenomenon helps avoid assuming that every time function lies in a linear growth list. It also clarifies the roles of O, Ω, and Θ: O induces a partial order on function classes, rather than a total order.

This lesson belongs to the **Growth Rates** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

After this lesson, the learner will be able to:

- Distinguish two functions of the same order, two functions with a Big-O ordering, and two incomparable functions.
- Interpret the Big-O relation as a partial order.
- Prove that two functions are incomparable using input subsequences.
- Analyze examples of oscillating functions and identify common upper bounds.
- Distinguish incomparability from the non-existence of the ratio limit.
- Apply this reasoning when analyzing algorithm costs that depend on input structure or type.

## 1. The familiar growth ordering does not cover all functions

For familiar positive functions, we can compare growth rates by examining ratios or using limit theorems:

\[
1 \prec \log n \prec n \prec n\log n \prec n^2 \prec n^3 \prec 2^n \prec n!
\]

Here, \(f\prec g\) means \(f(n)=o(g(n))\): the ratio \(f(n)/g(n)\) approaches 0 as n increases without bound.

Example:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow 0
\]

so:

\[
n\log n=o(n^2)
\]

Therefore \(n\log n=O(n^2)\), yet \(n^2\) is not O(n log n).

The list above is a useful ordering of common function families. It is not a law stating that for any two arbitrary functions f and g, one of the two relations always holds:

\[
f=O(g)\quad\text{or}\quad g=O(f)
\]

We can construct functions whose ratio is sometimes very small and sometimes very large on alternating input sequences. When both phenomena occur at arbitrarily large inputs, the two functions cannot be ordered under the Big-O relation.

## 2. Review of Big-O and Big-Omega relations

In this lesson, consider functions that are non-negative and eventually positive on sufficiently large positive integers. We use the definitions:

\[
f(n)=O(g(n))
\]

if there exist a constant \(c>0\) and a threshold \(n_0\) such that:

\[
f(n)\le c\,g(n)
\]

for all \(n\ge n_0\).

In other words, from some threshold onward, f always lies below a fixed multiple of g.

Similarly:

\[
f(n)=\Omega(g(n))
\]

if there exist \(c>0\) and \(n_0\) such that:

\[
f(n)\ge c\,g(n)
\]

for all \(n\ge n_0\).

Two functions have the same order when:

\[
f(n)=\Theta(g(n))
\]

meaning there exist positive constants bounding the ratio between the two functions from both above and below, or equivalently f is both O(g) and Ω(g).

These relations answer different questions:

- \(f=O(g)\): g is an asymptotic upper bound of f.
- \(f=\Omega(g)\): g is an asymptotic lower bound of f.
- \(f=\Theta(g)\): f and g have the same growth rate up to constant factors.

For two functions to be incomparable under Big-O, both of the following must hold simultaneously:

\[
f\notin O(g)
\quad\text{and}\quad
g\notin O(f)
\]

Lacking only one of the two relations is not enough.

## 3. Basic example: two functions swapping larger/smaller positions by parity

For positive integer n, define:

\[
f(n)=
\begin{cases}
n, & n\text{ even}\\
n^2, & n\text{ odd}
\end{cases}
\]

and:

\[
g(n)=
\begin{cases}
n^2, & n\text{ even}\\
n, & n\text{ odd}
\end{cases}
\]

Both functions are positive. At each input, one function takes the value n and the other takes the value n². However, which function takes the larger value changes according to the parity of n.

| n | f(n) | g(n) | Larger function |
|---:|---:|---:|---|
| 2 | 2 | 4 | g |
| 3 | 9 | 3 | f |
| 4 | 4 | 16 | g |
| 5 | 25 | 5 | f |
| 6 | 6 | 36 | g |
| 7 | 49 | 7 | f |
| 8 | 8 | 64 | g |
| 9 | 81 | 9 | f |

When n is even, g(n) is larger than f(n) by a factor of n. When n is odd, f(n) is larger than g(n) by a factor of n. These overtaking occurrences do not disappear as n grows large.

### 3.1. Proving f is not O(g)

Suppose to the contrary that f(n) = O(g(n)). Then there must exist a constant C > 0 and a threshold n₀ such that:

\[
f(n)\le Cg(n)
\]

for all n >= n₀.

Yet for every odd n:

\[
\frac{f(n)}{g(n)}=\frac{n^2}{n}=n
\]

We can choose an arbitrarily large odd n, larger than both n₀ and C. Then:

\[
f(n)>Cg(n)
\]

contradicting the assumption. Therefore:

\[
f\notin O(g)
\]

### 3.2. Proving g is not O(f)

The argument is similar. Suppose g(n) = O(f(n)). Then there exist C > 0 and n₀ such that:

\[
g(n)\le Cf(n)
\]

for all n >= n₀.

Yet for every even n:

\[
\frac{g(n)}{f(n)}=\frac{n^2}{n}=n
\]

Choosing sufficiently large even n, we have g(n) > C f(n), contradicting the assumption. Thus:

\[
g\notin O(f)
\]

Combining the two results:

\[
\boxed{f\notin O(g)\quad\text{and}\quad g\notin O(f)}
\]

The two functions are incomparable under Big-O.

### 3.3. They still share common upper and lower bounds

For every positive n:

\[
n\le f(n)\le n^2
\]

and:

\[
n\le g(n)\le n^2
\]

Therefore:

\[
f(n)=\Omega(n),\qquad f(n)=O(n^2)
\]

\[
g(n)=\Omega(n),\qquad g(n)=O(n^2)
\]

Both lie between n and n², yet neither function is always upper-bounded by a constant multiple of the other.

This is an important point: having common upper and lower bounds does not imply that two functions are comparable with each other.

## 4. Oscillating ratios and the incomparability condition

If g(n) is positive, we can examine the ratio:

\[
r(n)=\frac{f(n)}{g(n)}
\]

A convenient sufficient condition to prove that f is not O(g) is that the ratio r(n) is unbounded above on every tail of the input domain. Specifically, for every C > 0 and every threshold N, there must exist n >= N such that:

\[
\frac{f(n)}{g(n)}>C
\]

This means the ratio can be arbitrarily large at arbitrarily large inputs. If at the same time the reciprocal ratio can also be arbitrarily large, then the two functions are incomparable.

For the even-odd example:

\[
\frac{f(n)}{g(n)}=
\begin{cases}
1/n, & n\text{ even}\\
n, & n\text{ odd}
\end{cases}
\]

The ratio approaches 0 along even numbers, yet grows without bound along odd numbers. Thus, the ratio has no limit and is also unbounded above.

At the same time:

\[
\frac{g(n)}{f(n)}=
\begin{cases}
n, & n\text{ even}\\
1/n, & n\text{ odd}
\end{cases}
\]

The reverse ratio is also unbounded above.

### 4.1. Having no limit is not enough to conclude

Two statements must be distinguished:

- The ratio f(n)/g(n) has no limit.
- The ratio f(n)/g(n) is unbounded above.

The first statement does not automatically imply the second. A ratio can oscillate between finite values, such as:

\[
r(n)=
\begin{cases}
1, & n\text{ even}\\
2, & n\text{ odd}
\end{cases}
\]

The ratio does not converge, yet is still upper-bounded by 2. Therefore, if f/g = r then f = O(g).

Conversely, a ratio that is unbounded above can prove that f is not O(g), even though the ratio does not necessarily approach infinity over all n.

### 4.2. Using subsequences to argue

A subsequence is an input sequence selected from values of n according to a rule, such as taking only even n or only odd n. If an inequality property must hold for all sufficiently large n, it must also hold on every sufficiently large subsequence.

Therefore, to refute f = O(g), it suffices to find a subsequence \(n_k\) approaching infinity such that:

\[
\frac{f(n_k)}{g(n_k)}\longrightarrow\infty
\]

Similarly, to refute g = O(f), find another subsequence \(m_k\) such that:

\[
\frac{g(m_k)}{f(m_k)}\longrightarrow\infty
\]

In the example above, one can choose:

- \(n_k=2k+1\), the sequence of odd numbers, so that f/g = n_k grows without bound.
- \(m_k=2k\), the sequence of even numbers, so that g/f = m_k grows without bound.

Proving via subsequences is usually shorter and clearer than trying to find the limit of the ratio over the entire domain.

## 5. The Big-O relation is a partial order

A total order relation requires every pair of elements to be comparable: for any two elements a and b, either a <= b or b <= a must hold.

The Big-O relation does not satisfy this requirement on the set of all non-negative functions. The example in Section 3 shows there is a pair f, g such that:

\[
f\notin O(g),\qquad g\notin O(f)
\]

Therefore, Big-O does not form a total order.

Big-O has the properties of a **preorder** on suitable functions:

- **Reflexivity:** \(f=O(f)\).
- **Transitivity:** if f = O(g) and g = O(h), then f = O(h).

However, it does not have antisymmetry on individual functions. It is possible to have simultaneously:

\[
f=O(g)\quad\text{and}\quad g=O(f)
\]

while f and g are not the same function.

Example:

\[
f(n)=n,\qquad g(n)=5n
\]

We have f = O(g) and g = O(f), even though f(n) differs from g(n) for all positive n.

### 5.1. Using Θ to group functions of the same order

We define the equivalence relation:

\[
f\sim_\Theta g
\quad\Longleftrightarrow\quad
f=\Theta(g)
\]

This relation partitions functions into equivalence classes. All functions in the same class have the same growth rate up to constant factors.

For example, the functions:

\[
n,\quad 7n,\quad 0.01n+20
\]

all belong to the class Θ(n), considering sufficiently large n and non-negative functions.

When treating each Θ class as an element, the Big-O relation between classes becomes a partial order: two classes may be comparable, or incomparable.

### 5.2. Relation diagram

We can visualize some familiar growth classes as follows:

\[
[\Theta(1)]
\prec
[\Theta(\log n)]
\prec
[\Theta(n)]
\prec
[\Theta(n^2)]
\]

This is a chain that is completely comparable within the stated group of functions. Yet when classes formed by oscillating functions are added, the diagram can branch:

- One class can lie below another class.
- Two classes can have the same order.
- Two classes can be incomparable.

One should not regard the familiar growth diagram as a list covering every mathematical function that can arise.

## 6. Some relationships between incomparable functions

When f and g are incomparable, that does not mean they share no common information at all. We can still find upper bounds, lower bounds, sums, maxima, or minima of them.

For two positive functions f and g, define the upper envelope function:

\[
h(n)=\max(f(n),g(n))
\]

Then we always have:

\[
f(n)\le h(n),\qquad g(n)\le h(n)
\]

so:

\[
f=O(h),\qquad g=O(h)
\]

Similarly, set:

\[
\ell(n)=\min(f(n),g(n))
\]

then:

\[
\ell(n)\le f(n),\qquad \ell(n)\le g(n)
\]

For the even-odd example:

\[
\max(f(n),g(n))=n^2
\]

and:

\[
\min(f(n),g(n))=n
\]

At the same time:

\[
f(n)+g(n)=n+n^2=\Theta(n^2)
\]

Even though f and g are incomparable, their sum and maximum still have a clear order.

### 6.1. A common upper bound does not create an ordering between two functions

If f = O(h) and g = O(h), we only know both lie below h. One cannot deduce f = O(g) or g = O(f).

For example, both f and g in Section 3 are O(n²), yet they are incomparable with each other.

### 6.2. A common lower bound also does not create an ordering

Similarly, if f = Ω(l) and g = Ω(l), both are at least a multiple of l. That does not say which function is larger than the other.

In the even-odd example, both are Ω(n), yet remain incomparable.

### 6.3. Sum of two non-negative functions

For non-negative f, g:

\[
\max(f(n),g(n))
\le f(n)+g(n)
\le 2\max(f(n),g(n))
\]

Therefore:

\[
f+g=\Theta(\max(f,g))
\]

This order identity is useful when aggregating multiple sources of non-negative cost. It indicates that the sum has the same order as the largest component at each input, even though which component is largest may change with n.

## 7. Construction examples from two subsequences

We can construct a pair of incomparable functions by splitting the input domain into two alternating subsequences, and letting each function dominate on one sequence.

General construction:

1. Choose a subsequence A approaching infinity.
2. On A, make f larger than g by an unboundedly growing factor.
3. Choose another subsequence B also approaching infinity.
4. On B, make g larger than f by an unboundedly growing factor.
5. Check that both functions remain defined on the entire domain and are non-negative.

The even-odd example is the simplest case:

- Sequence A is the odd numbers.
- Sequence B is the even numbers.
- On A, f/g = n.
- On B, g/f = n.

Because both subsequences are unbounded, every threshold n₀ has inputs that continue to cause the corresponding Big-O inequality to fail.

### 7.1. Subsequences other than parity can be used

Parity does not have to be used. One can use:

- Numbers divisible by 3 and the remaining numbers.
- Alternating input intervals.
- Index sequences generated by a fast-growing rule.
- Points where two functions oscillate with different periods.

What matters is not the specific domain-splitting rule, but that each side has an arbitrarily large sequence of inputs on which the ratio exceeds every fixed constant.

### 7.2. An interval-based example

One can partition the number line into intervals of increasing length. On the first interval, f is much larger than g; on the next interval, g is much larger than f; then repeat with larger factors.

This approach shows that incomparability does not depend on parity. It occurs when two functions have alternating growth phases, preventing either function from maintaining the role of a constant upper bound on the other.

When writing an interval-based example, one must fully define the interval bounds and function values, and verify the input sequences producing unbounded ratios in both directions. One should not just say generally that "the two functions oscillate" without an argument.

## 8. Non-monotonic functions and limitations of oscillating examples

The even-odd example has values that go up and down as n increases. Therefore, f and g are not monotonic functions.

In algorithm analysis, worst-case cost for maximum size n is often defined by taking the maximum over all inputs of size at most n. Cost functions of this type are usually non-decreasing in n, because the set of inputs considered expands as n increases.

That does not invalidate the even-odd example: the example proves that on the set of all non-negative functions, Big-O is not a total order. Yet when modeling a specific algorithm, we need to pay attention to the structure of the cost function and how input size is defined.

### 8.1. A pair of non-decreasing sequences that are still incomparable

It is possible to construct two non-decreasing sequences whose ratio alternates in becoming arbitrarily large at each stage.

Start with:

\[
f_0=g_0=2
\]

For odd k, set:

\[
f_k=g_{k-1}^2,\qquad g_k=g_{k-1}
\]

For even k, set:

\[
f_k=f_{k-1},\qquad g_k=f_{k-1}^2
\]

Both sequences are non-decreasing. At odd steps, f is raised to the square of the previous g, making f/g large. At even steps, g is raised to the square of f, making f/g small.

The ratios alternate with unbounded magnitude in both directions. If we treat k as the input size and use these values as two functions on positive integers, we obtain a non-decreasing example that is still incomparable.

This example grows very fast and is primarily of theoretical significance. It shows that monotonicity alone does not guarantee that two functions are comparable.

### 8.2. How to interpret this for algorithm costs

If a cost function is non-decreasing, we can rule out some simple oscillation patterns like the even-odd example, yet still cannot conclude that every pair of non-decreasing functions has a Big-O ordering.

When analyzing practical costs, use the structure of the algorithm to find bounds instead of relying on intuition that a function "looks like it grows faster". If two expressions are complex:

- Specify the parameter domain.
- Compare the ratio if the denominator is positive.
- Find a subsequence that makes the ratio arbitrarily large.
- Or find constants and a threshold to prove a Big-O relation.

## 9. Distinguishing three commonly confused situations

When comparing f and g, there are three main cases.

| Case | Relation | Meaning |
|---|---|---|
| Same order | f = Θ(g) | Each function upper- and lower-bounds the other up to constant factors |
| One-way order | f = O(g), yet g is not O(f) | g grows faster in the Big-O sense |
| Incomparable | f is not O(g), and g is not O(f) | Each function surpasses the other depending on large inputs |

Examples:

**Same order**

\[
f(n)=3n+1,\qquad g(n)=100n
\]

We have f = Θ(g).

**One-way order**

\[
f(n)=n\log n,\qquad g(n)=n^2
\]

We have f = O(g), yet g is not O(f).

**Incomparable**

\[
f(n)=
\begin{cases}
n,& n\text{ even}\\
n^2,& n\text{ odd}
\end{cases}
\quad
g(n)=
\begin{cases}
n^2,& n\text{ even}\\
n,& n\text{ odd}
\end{cases}
\]

We have f is not O(g) and g is not O(f).

One must not call every pair of functions that are "not the same Θ" incomparable. If f = O(g) yet g is not O(f), they still have a one-way Big-O order.

## 10. How to prove two functions are incomparable

A clear proof needs two independent parts.

### Step 1: Prove f is not O(g)

By the negated definition, for every constant C > 0 and every threshold n₀, one must show there exists n >= n₀ such that:

\[
f(n)>Cg(n)
\]

A common method is to choose a subsequence n_k approaching infinity and prove:

\[
\frac{f(n_k)}{g(n_k)}\to\infty
\]

### Step 2: Prove g is not O(f)

Similarly, find a subsequence m_k approaching infinity such that:

\[
\frac{g(m_k)}{f(m_k)}\to\infty
\]

### Step 3: Conclude

When both parts have been proven:

\[
\boxed{f\notin O(g)\ \land\ g\notin O(f)}
\]

we conclude the two functions are incomparable under Big-O.

### 10.1. Full application to the even-odd example

For every odd n:

\[
f(n)=n^2,\qquad g(n)=n
\]

Given any C and n₀, choose an odd n > max(C, n₀). Then:

\[
f(n)=n^2>Cn=Cg(n)
\]

Therefore there do not exist c, n₀ satisfying the definition f = O(g).

For every even n:

\[
g(n)=n^2,\qquad f(n)=n
\]

Choose an even n > max(C, n₀); we have:

\[
g(n)=n^2>Cn=Cf(n)
\]

Therefore there do not exist c, n₀ satisfying the definition g = O(f).

Both proofs consider every possible choice of constant and threshold, thus completing the conclusion.

## 11. When does this phenomenon appear in algorithm analysis?

Incomparable functions are usually not the first form of result from a simple algorithm like array traversal or sorting. However, this idea is meaningful in situations where cost depends on multiple factors or exhibits oscillating behavior.

### 11.1. Cost depending on input structure

An algorithm may perform few operations on one group of input sizes and many operations on another group. If two structural parameters vary according to different rules, the cost expressions may lack a one-way Big-O relation unless constraints between the parameters are stated.

For example, costs have the form:

\[
T(n,m)=n^2+m
\]

and:

\[
S(n,m)=n+m^2
\]

Without a relationship between n and m, one cannot rank the two expressions based solely on the exponent of n. On the domain m = 1, T can be larger than S in order of n; on the domain n = 1, S can be larger than T in order of m.

For multivariable functions, the domain of pairs (n,m) under consideration must be clearly stated. Incomparability then applies over the specified parameter domain.

### 11.2. Best, average, and worst cases

An algorithm can have different cost functions depending on input type. For example, a procedure can be very fast on already sorted data and much slower on reversed data.

When comparing two algorithms, the same criterion must be set:

- Best case against best case.
- Worst case against worst case.
- Expected cost over the same input distribution.

If quantities defined differently are compared, conclusions about growth order may be meaningless.

### 11.3. Cost functions across multiple resources

One algorithm may use less time yet more memory, while another algorithm uses less memory yet more time. In that case, one should not force the two options into a single ordering when the evaluation objective has multiple criteria.

Each option can be represented by a pair:

\[
(T(n),S(n))
\]

where T is time and S is memory. An option that is better in time is not necessarily better in memory. This is multi-criteria comparison, related to partial order yet distinct from the Big-O relation between two single-variable functions.

## 12. Multiple parameters and comparison domains

For multivariable functions, O notation must be understood on a specific domain. For instance, consider:

\[
f(n,m)=n^2+m,\qquad
g(n,m)=n+m^2
\]

If the domain considered only has m = n, then:

\[
f(n,n)=n^2+n=\Theta(n^2)
\]

\[
g(n,n)=n+n^2=\Theta(n^2)
\]

The two functions have the same order on that domain.

If m is allowed to vary independently, we can choose different paths in the parameter plane:

- Along m = 1, f has order n² while g has order n.
- Along n = 1, f has order m while g has order m².

Therefore, one cannot say one function always upper-bounds the other over the entire domain where n,m are independently unbounded.

### 12.1. Domain constraints can change the conclusion

If the problem gives m <= n, we have:

\[
f(n,m)=n^2+m=\Theta(n^2)
\]

because m <= n <= n² for n >= 1.

Meanwhile:

\[
g(n,m)=n+m^2
\]

can reach Θ(n²) when m = n, yet if m is small, g may only be Θ(n). Over the entire domain 1 <= m <= n, g = O(n²) and f = Θ(n²); thus f = Ω(g), yet g is not necessarily Ω(f) along every path if m is kept small.

Writing multivariable bounds must clearly state the domain. An expression can have different relationships on two different parameter domains.

### 12.2. Using a combined size

Sometimes one can set N = n + m to reduce to a single combined variable. However, one must prove the expression is bounded in terms of N over the entire domain.

For non-negative n,m:

\[
n\le N,\qquad m\le N
\]

so:

\[
n^2+m\le N^2+N=O(N^2)
\]

and:

\[
n+m^2\le N+N^2=O(N^2)
\]

Both are O(N²). Yet this only gives a common upper bound in N; it does not automatically prove they share the same Θ or are comparable in a tighter sense.

## 13. Role of common upper bounds and algorithm selection

When two functions are incomparable, we can still find a function h that upper-bounds both. For non-negative functions, a natural choice is:

\[
h(n)=\max(f(n),g(n))
\]

If the goal is to guarantee resource limits in all cases, h can serve as a common upper bound.

However, replacing both f and g with h can lose information about which cases make each function large. If a deployment decision depends on input distribution or operating conditions, more detailed information must be kept.

Some evaluation directions:

- Compare values at practical input sizes.
- Examine characteristic subsequences or input classes.
- Compute expectation if a reasonable probability distribution exists.
- Look at worst-case bounds if strict limits must be guaranteed.
- Consider time, memory, and I/O cost simultaneously.

Being incomparable under Big-O does not mean two algorithms cannot be compared in practice. It only states that there is no one-way asymptotic upper-bound relation between the two functions on the domain under consideration.

## 14. Common mistakes

1. **Assuming every pair of functions is comparable.** Big-O forms a partial order, not a total order.
2. **Proving only that f is not O(g).** One must also prove that g is not O(f) to conclude incomparability.
3. **Confusing having no limit with being unbounded.** A ratio can oscillate while still remaining bounded.
4. **Using a few small values as proof.** Arguments must hold on arbitrarily large inputs.
5. **Failing to specify subsequences.** Subsequences help pinpoint where the ratio exceeds every constant.
6. **Confusing not sharing Θ with being incomparable.** Two functions can have a one-way Big-O order without sharing Θ.
7. **Ignoring the parameter domain in multivariable problems.** The relationship between two functions can change depending on domain constraints.
8. **Using oscillating functions without checking definitions.** One must verify that both functions are well-defined, non-negative, and have arbitrarily large ratios in both directions.
9. **Inferring a relation between two functions from a common upper bound.** Both being O(h) does not make them comparable with each other.
10. **Equating asymptotic order with practical performance.** Constants, input distribution, and cost model still affect deployment decisions.

## 15. Self-check exercises

### Exercise 1: Classifying the relationship

Given:

\[
f(n)=n,\qquad g(n)=n^2
\]

Are the two functions incomparable under Big-O?

**Answer:** No. We have f = O(g), because n <= n² for n >= 1. Yet g is not O(f), because g/f = n is unbounded. This is a one-way Big-O relationship.

### Exercise 2: Two functions of the same order

Given:

\[
f(n)=7n+2,\qquad g(n)=100n
\]

Classify the relationship.

**Answer:** For sufficiently large n, both are upper- and lower-bounded by positive multiples of n. Therefore:

\[
f(n)=\Theta(n),\qquad g(n)=\Theta(n)
\]

The two functions have the same order, so they are comparable in both Big-O directions.

### Exercise 3: Proving incomparability

Given:

\[
f(n)=
\begin{cases}
n,& n\text{ even}\\
n^3,& n\text{ odd}
\end{cases}
\]

\[
g(n)=
\begin{cases}
n^3,& n\text{ even}\\
n,& n\text{ odd}
\end{cases}
\]

Prove that f and g are incomparable.

**Answer:**

For odd n, f/g = n², which is unbounded, so f is not O(g). For even n, g/f = n², which is unbounded, so g is not O(f). Thus the two functions are incomparable.

### Exercise 4: Non-convergent ratio

Given:

\[
r(n)=
\begin{cases}
1,& n\text{ even}\\
2,& n\text{ odd}
\end{cases}
\]

If f/g = r and g is positive, can we conclude f is not O(g)?

**Answer:** No. Even though r has no limit, it is upper-bounded by 2. Therefore f <= 2g and f = O(g). Non-convergence is not synonymous with unboundedness.

### Exercise 5: Common upper bound

For the two functions in Exercise 3, find a simple common upper bound.

**Answer:**

For every positive n, f(n) <= n³ and g(n) <= n³. Therefore n³ is a common upper bound:

\[
f(n)=O(n^3),\qquad g(n)=O(n^3)
\]

The common bound does not change the conclusion that f and g are incomparable with each other.

### Exercise 6: Multivariable relationship

Given:

\[
f(n,m)=n^2+m,\qquad g(n,m)=n+m^2
\]

On the domain m = n, what order do the two functions have?

**Answer:**

Substitute m = n:

\[
f(n,n)=n^2+n,\qquad
g(n,n)=n+n^2
\]

Both belong to Θ(n²). On this domain, they have the same order. The conclusion does not automatically apply when n and m vary independently.

### Exercise 7: Checking an invalid argument

Someone says: "f and g are both O(n²), therefore f = O(g) or g = O(f)." Is this argument valid?

**Answer:** False. Sharing an upper bound does not imply a Big-O relation between the two functions. The even-odd pair of functions in Section 3 are both O(n²) yet are incomparable with each other.

## 16. Analysis procedure when growth order has not yet been determined

When comparing two functions f and g, follow this sequence:

1. Identify the input domain and ensure both functions are considered on the same domain.
2. Check whether the functions are non-negative and the denominator is positive if using ratios.
3. Try to prove f = O(g) using a specific constant and threshold.
4. If no bound can be found, find a subsequence making f/g grow unboundedly to refute f = O(g).
5. Perform the analogous check for g = O(f).
6. Classify the result: same Θ, one-way order, or incomparable.
7. If an overarching bound is needed, use the maximum function or a proven common upper bound.
8. With multiple parameters, clearly state the domain and constraints before concluding.

Big-O is very useful for ordering familiar growth rates, yet this relation forms only a partial order on function classes. When two functions are incomparable, one must prove the failure of both upper-bound directions, typically via two different subsequences. That approach helps analyze oscillating expressions, multivariable costs, and situations that do not fit into a single linear growth list more accurately.
