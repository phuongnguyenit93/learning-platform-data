# Multivariable induction and lexicographic order

Mathematical induction is usually introduced with a single natural variable \(n\): prove the base case, then prove the statement at \(n\) implies the statement at \(n+1\). In computer science, many states have multiple components, such as a cell in a two-dimensional table, a pair of numbers in an algorithm, or a tuple of indices in a data structure. In those cases, we need to extend induction to reason over multiple variables.

Multivariable induction allows proving that a property holds for every tuple of natural numbers. Lexicographic induction arranges tuples into a structured order: comparing the first component where they differ. This is also the foundation for proving an algorithm terminates when one component decreases while subsequent components may change or increase.

## 1. Review of single-variable induction

For \(P(n)\) a statement about a natural number \(n\), the principle of mathematical induction states that if:

1. **Base case:** \(P(0)\) is true.
2. **Inductive step:** for all \(n\in\mathbb N\), \(P(n)\rightarrow P(n+1)\).

then \(P(n)\) holds for all \(n\in\mathbb N\). In this lesson, we use the convention \(\mathbb N=\{0,1,2,\ldots\}\). If a problem starts from 1 or a number \(n_0\), simply replace the base case and index domain accordingly.

For example, to prove:

\[
1+2+\cdots+n=\frac{n(n+1)}2,
\]

we check \(n=0\), when both sides equal 0. Assume the formula holds at \(n\), then:

\[
\begin{aligned}
1+\cdots+n+(n+1)
&=\frac{n(n+1)}2+(n+1)\\
&=\frac{(n+1)(n+2)}2.
\end{aligned}
\]

That is precisely the formula at \(n+1\).

The core point is that every inductive step must clearly state which statement is assumed true and which statement is deduced from it.

## 2. Induction on two variables

Suppose we need to prove \(P(m,n)\) holds for all \(m,n\in\mathbb N\). We can construct induction along two coordinates.

### 2.1. Induction on a two-dimensional grid

A sufficient principle is to prove three things:

1. \(P(0,0)\) is true.
2. For all \(m,n\), if \(P(m,n)\) is true then \(P(m+1,n)\) is true.
3. For all \(m,n\), if \(P(m,n)\) is true then \(P(m,n+1)\) is true.

Then \(P(m,n)\) holds for every pair of natural numbers. Indeed, from \((0,0)\), we can reach any \((m,n)\) by incrementing the first coordinate \(m\) times and the second coordinate \(n\) times. Each step preserves the truth of \(P\).

We can picture pairs \((m,n)\) lying on a grid:

~~~text
(0,2)  -> (1,2)  -> (2,2)  -> ...
  ^        ^         ^
(0,1)  -> (1,1)  -> (2,1)  -> ...
  ^        ^         ^
(0,0)  -> (1,0)  -> (2,0)  -> ...
~~~

Arrows indicate a step incrementing one coordinate. From the origin cell, every cell in the grid is reachable in finitely many steps.

### 2.2. Example: counting cells in a rectangle

Consider the statement:

\[
P(m,n):\quad
\sum_{i=0}^{m}\sum_{j=0}^{n}1=(m+1)(n+1).
\]

We prove it by two-dimensional induction.

**Base case.** For \(m=n=0\):

\[
\sum_{i=0}^{0}\sum_{j=0}^{0}1=1=(0+1)(0+1).
\]

**Incrementing the first coordinate.** Assume \(P(m,n)\) is true. When increasing \(m\) to \(m+1\), we add a row consisting of \(n+1\) terms equal to 1:

\[
\begin{aligned}
\sum_{i=0}^{m+1}\sum_{j=0}^{n}1
&=\sum_{i=0}^{m}\sum_{j=0}^{n}1+(n+1)\\
&=(m+1)(n+1)+(n+1)\\
&=(m+2)(n+1).
\end{aligned}
\]

Thus \(P(m+1,n)\) is true.

**Incrementing the second coordinate.** Similarly, increasing \(n\) to \(n+1\) adds a column consisting of \(m+1\) terms:

\[
\begin{aligned}
\sum_{i=0}^{m}\sum_{j=0}^{n+1}1
&=\sum_{i=0}^{m}\sum_{j=0}^{n}1+(m+1)\\
&=(m+1)(n+1)+(m+1)\\
&=(m+1)(n+2).
\end{aligned}
\]

Thus \(P(m,n+1)\) is true. By two-dimensional induction, the formula holds for all \(m,n\in\mathbb N\). Combinatorially, this is simply the number of index pairs \((i,j)\) with \(0\le i\le m\) and \(0\le j\le n\).

### 2.3. Nested induction

Another way to organize a proof is using nested induction:

1. For each fixed \(m\), prove \(P(m,n)\) holds for all \(n\) by induction on \(n\).
2. Use induction on \(m\) to prove that the conclusion "\(P(m,n)\) holds for all \(n\)" holds for all \(m\).

Let:

\[
Q(m):\quad \forall n\in\mathbb N,\ P(m,n).
\]

We prove \(Q(m)\) by induction on \(m\):

- **Outer base case:** prove \(Q(0)\). This is carried out by induction on \(n\): check \(P(0,0)\), then prove \(P(0,n)\rightarrow P(0,n+1)\).
- **Outer step:** assume \(Q(m)\), i.e., \(P(m,n)\) holds for all \(n\). To prove \(Q(m+1)\), again use induction on \(n\): check \(P(m+1,0)\), then prove \(P(m+1,n)\rightarrow P(m+1,n+1)\). Both inner steps may use the hypothesis \(Q(m)\) if the formula needs values from the previous row.

The specific base conditions and implications depend on the problem; what must be maintained is that each layer of induction has its own proved base case and transition step.

Nested induction is especially suitable when a formula has two indices with one index held fixed during the inner proof loop. One should not merely write "induct on both \(m,n\)" while omitting the order and the hypotheses used at each layer.

## 3. Strong induction and order relations

Strong induction on \(\mathbb N\) allows, in the step proving \(P(n)\), assuming \(P(k)\) holds for all \(k<n\), instead of assuming only \(P(n-1)\). This principle is useful when the current case depends on multiple smaller cases.

With multiple variables, the analogous question is: how do we determine which pairs are "smaller" than the pair under consideration? An important choice is lexicographic order.

## 4. Lexicographic order on pairs of natural numbers

For two pairs \((a,b)\) and \((c,d)\), we say:

\[
(a,b)<_{\mathrm{lex}}(c,d)
\]

if:

\[
(a<c)\quad\text{or}\quad(a=c\land b<d).
\]

We compare the first coordinate first. Only when the two first coordinates are equal do we compare the second coordinate. The rule is like alphabetical order when sorting words: compare the first letter, and if equal then inspect the next letter.

Examples:

- \((1,100)<_{\mathrm{lex}}(2,0)\), because \(1<2\), even though \(100>0\).
- \((3,4)<_{\mathrm{lex}}(3,7)\), because the first coordinates are equal and \(4<7\).
- \((2,9)>_{\mathrm{lex}}(2,5)\), because the first coordinates are equal and \(9>5\).

Lexicographic order differs from coordinatewise order. In lexicographic order, only the first differing coordinate decides the result; it does not require all coordinates to increase or decrease together.

For \(k\)-tuples, we compare from left to right and use the first differing coordinate to decide:

\[
(a_1,\ldots,a_k)<_{\mathrm{lex}}(b_1,\ldots,b_k)
\]

if there exists a position \(r\) such that \(a_i=b_i\) for all \(i<r\), and \(a_r<b_r\).

## 5. Why is lexicographic order on tuples of natural numbers well-founded?

An order relation is called **well-founded** if there does not exist an infinite strictly decreasing sequence under that relation. This property guarantees a process cannot decrease forever without terminating.

Lexicographic order on \(\mathbb N^2\), with the first coordinate prioritized, is well-founded. We can prove this by choosing a least element:

1. Take a nonempty subset \(S\subseteq\mathbb N^2\).
2. Among all first coordinates appearing in the pairs of \(S\), choose the smallest value \(a\).
3. Among the pairs in \(S\) whose first coordinate equals \(a\), choose the smallest second coordinate \(b\).
4. Then \((a,b)\) is the least element of \(S\) under lexicographic order.

Because every nonempty subset has a least element, this order is well-founded. Equivalently, there cannot be an infinite sequence:

\[
(a_0,b_0)>_{\mathrm{lex}}(a_1,b_1)>_{\mathrm{lex}}\cdots
\]

with all \(a_i,b_i\in\mathbb N\).

Intuitively, the first coordinate cannot decrease infinitely. If it eventually stays constant, the second coordinate cannot decrease infinitely either. For finite tuples of coordinates, this argument extends coordinate by coordinate.

## 6. Principle of lexicographic induction

For a statement \(P(m,n)\), the principle of strong lexicographic induction states that: if for every pair \((m,n)\), from the assumption that \(P(i,j)\) holds for all pairs smaller than \((m,n)\) in lexicographic order, we can deduce \(P(m,n)\), then \(P(m,n)\) holds for every pair in \(\mathbb N^2\).

Written formally:

\[
\left[
\forall m,n\in\mathbb N,\ 
\left(
\forall(i,j)<_{\mathrm{lex}}(m,n),\ P(i,j)
\right)\rightarrow P(m,n)
\right]
\]

\[
\Longrightarrow\quad
\forall m,n\in\mathbb N,\ P(m,n).
\]

The condition \((i,j)<_{\mathrm{lex}}(m,n)\) includes two cases:

- \(i<m\), with \(j\) any natural number.
- \(i=m\) and \(j<n\).

That means when proving \(P(m,n)\), we are allowed to use all cases in previous rows and the elements preceding it in the same row. This is strong induction along a well-founded order, not merely two coordinatewise increment steps.

### 6.1. Organizing a proof by rows

With the order prioritizing the first coordinate, we can interpret lexicographic induction as follows:

1. Assume \(P(i,j)\) has been proved for all \(i<m\) and all \(j\).
2. For fixed \(m\), prove \(P(m,n)\) by strong induction on \(n\), using the cases \(P(m,j)\) with \(j<n\).
3. After completing row \(m\), move to the next row.

Because each row is proved by induction on natural numbers, and the current row relies only on earlier rows, all pairs are covered. This interpretation clarifies why a row having infinitely many elements poses no obstacle: each element \((m,n)\) only needs elements with second index smaller than \(n\) in that row.

### 6.2. Example of a recursive definition by lexicographic order

Suppose a function \(F:\mathbb N^2\to D\) is defined so that the value at \((m,n)\) depends only on values at pairs smaller in lexicographic order. For instance:

- \(F(0,0)\) is given directly.
- \(F(0,n)\), for \(n>0\), is computed from \(F(0,n-1)\).
- \(F(m,0)\), for \(m>0\), is computed from some values \(F(m-1,j)\).
- \(F(m,n)\), for \(m,n>0\), is computed from \(F(m,n-1)\) and values in row \(m-1\).

Every recursive call moves to a pair smaller in lexicographic order. Because that order is well-founded, the definition process cannot recede infinitely. This provides the basis for proving the function is well-defined for all input pairs, provided each recursive case is completely defined and all calls stay within the given domain.

## 7. Using lexicographic order to prove algorithm termination

A **ranking function** maps the state of an algorithm into a set with a well-founded order. If every iteration step strictly decreases the ranking value, the algorithm cannot execute infinitely many steps.

For a state with two natural variables \(x,y\), we can choose:

\[
\rho(x,y)=(x,y)
\]

and compare \(\rho\) values in lexicographic order, prioritizing \(x\).

Consider the algorithm:

~~~text
while x > 0 or y > 0:
    if y > 0:
        y = y - 1
    else:
        x = x - 1
        y = x + 2
~~~

Assume initially \(x,y\in\mathbb N\). We check each branch:

- If \(y>0\), \(x\) stays unchanged while \(y\) decreases by 1. Therefore \((x,y-1)<_{\mathrm{lex}}(x,y)\).
- If \(y=0\) and the loop still runs, we have \(x>0\). After the decrement statement, the first coordinate becomes \(x-1\); the second coordinate is set to \(x+2\) using the new value. Even though the second coordinate increases, we still have \((x-1,x+2)<_{\mathrm{lex}}(x,0)\) because the first coordinate decreased.

In both branches, the pair \((x,y)\) strictly decreases in lexicographic order on \(\mathbb N^2\). Because this order is well-founded, there cannot be infinitely many iterations. When the loop stops, the condition \(x>0\) or \(y>0\) is false, so \(x=y=0\).

This example shows that a secondary variable can be reset to a large value after the priority variable decreases. That is still consistent with a termination proof if the entire ranking tuple decreases in lexicographic order.

## 8. Distinguishing lexicographic order and coordinatewise order

For pairs of numbers:

- **Coordinatewise order:** \((a,b)\le(c,d)\) when \(a\le c\) and \(b\le d\). This is a partial order; there are incomparable pairs.
- **Lexicographic order:** compares the first differing coordinate. For any two pairs of natural numbers, we can always compare them.

For example, \((1,8)\) and \((2,3)\) are incomparable under coordinatewise order because the first coordinate of the first pair is smaller, yet its second coordinate is larger. Under lexicographic order, \((1,8)<_{\mathrm{lex}}(2,3)\).

Lexicographic order is useful when an algorithm step can improve the priority component, even if subsequent components temporarily worsen. Conversely, if all components are required to be non-increasing, coordinatewise order may be a more suitable model.

## 9. Induction on tuples of more than two variables

For a \(k\)-tuple of natural numbers:

\[
\mathbf n=(n_1,n_2,\ldots,n_k),
\]

lexicographic order prioritizes the first coordinate, then the second, continuing to the \(k\)-th coordinate. Tuple \(\mathbf a\) is smaller than \(\mathbf b\) if at the first differing coordinate, the component of \(\mathbf a\) is smaller than the corresponding component of \(\mathbf b\).

Lexicographic order on \(\mathbb N^k\), for finite \(k\), is well-founded. This can be proved by choosing the smallest first coordinate appearing in the set under consideration, then choosing the smallest second coordinate among tuples with that chosen first coordinate, and continuing to the last coordinate.

The strong induction principle remains the same: to prove \(P(\mathbf n)\), assume \(P(\mathbf m)\) holds for all tuples \(\mathbf m<_{\mathrm{lex}}\mathbf n\), and deduce \(P(\mathbf n)\).

When designing a ranking function for an algorithm, the priority order of the coordinates must be chosen so that every state transition decreases under that order. Merely saying "one component decreases" is insufficient without specifying which component is prioritized and whether earlier components change.

## 10. Common mistakes

| Mistake | Problem | How to check |
|---|---|---|
| Checking only \(P(0,0)\) | A single base case does not prove the other pairs | Explicitly state coordinate increment steps or inductive hypothesis |
| Proving only incrementing \(m\), skipping \(n\) | Does not cover all pairs | Use grid induction, nested induction, or lexicographic induction appropriately |
| Using hypothesis \(P(m,n)\) to deduce every \(P(m+1,n)\) without proof | Inductive step has not been established | Write the specific transformation from hypothesis to conclusion |
| Confusing lexicographic order with coordinatewise order | May wrongly conclude pairs are incomparable | Compare the first differing coordinate |
| Allowing a later coordinate to increase without checking the priority coordinate | Have not proved the tuple decreases | Check the first priority component that changes |
| Using a non-well-founded order | An infinite decreasing sequence may exist | Prove every nonempty subset has a least element |
| Ranking function has negative values or lies outside a well-founded domain | Termination argument does not apply | Identify the ranking domain and prove every valid state belongs to it |
| Failing to check all loop branches | One branch might fail to decrease the rank | Analyze each state-transition branch separately |

## 11. Self-check exercises

**Question 1.** State the two-dimensional induction principle on \(\mathbb N^2\) using a base case and two coordinate increment steps.

**Question 2.** Compare \((2,100)\) and \((3,0)\) under lexicographic order. Why does the result not depend on \(100>0\)?

**Question 3.** Prove that lexicographic order on \(\mathbb N^2\) is well-founded by choosing the least element of a nonempty subset.

**Question 4.** An algorithm has state \((a,b)\in\mathbb N^2\). Each step either decreases \(b\) when \(b>0\), or when \(b=0\) decreases \(a\) and reassigns \(b\) to an arbitrary natural value. Choose a ranking function and explain why the algorithm terminates.

**Question 5.** Distinguish two-dimensional grid induction and strong lexicographic induction. Which hypotheses does each approach require in the inductive step?

**Question 6.** Why can we not conclude a pair decreases in lexicographic order merely from the second coordinate decreasing?

### Suggested answers

1. Prove \(P(0,0)\), \(P(m,n)\rightarrow P(m+1,n)\), and \(P(m,n)\rightarrow P(m,n+1)\) for all \(m,n\in\mathbb N\).
2. \((2,100)<_{\mathrm{lex}}(3,0)\), because the first coordinate \(2<3\) decides the result.
3. Choose the smallest first coordinate appearing in the set, then choose the smallest second coordinate among pairs with that first coordinate. The resulting pair is least in lexicographic order.
4. Use \(\rho(a,b)=(a,b)\). When \(b>0\), the first coordinate stays unchanged and the second coordinate decreases. When \(b=0\), the first coordinate decreases; the new value of \(b\) does not affect the order because the priority coordinate already decreased.
5. Grid induction uses one base case and two single-coordinate increment steps. Strong lexicographic induction assumes the statement holds for all pairs smaller in lexicographic order.
6. Because if the first coordinate increases then the new pair is larger in lexicographic order, regardless of how much the second coordinate decreases.

## Conclusion

Multivariable induction extends inductive reasoning to tuples of indices, while lexicographic order provides a way to arrange tuples for applying strong induction. On tuples of natural numbers with finitely many coordinates, lexicographic order is well-founded: there is no infinite decreasing sequence. Therefore, it both supports proving recursive properties and yields ranking functions to prove algorithm termination, even when one component decreases while subsequent components are reset or increased.
