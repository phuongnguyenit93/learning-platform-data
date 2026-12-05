# Adding, multiplying, and taking the maximum of non-negative functions

When analyzing time or memory, the cost of an algorithm is often composed of multiple parts: stages running sequentially, repeated operations, or different processing branches. To simplify the expression, we need to know how to add, multiply, and take the maximum of cost functions without losing important asymptotic information. For non-negative functions, these operations have very useful rules: the sum of a fixed number of functions is equivalent in growth order to the largest function; bounds of products can be multiplied; and the maximum of functions indicates the dominant branch or case.

This lesson belongs to the **Asymptotic Notation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module teaches how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. The rules in this lesson help combine cost parts into an overall expression and identify the component that determines the growth rate.

## 1. Assumptions and notation

Let \(f(n)\), \(g(n)\), \(h(n)\) be functions describing cost as a function of input size \(n\). In this lesson, we assume cost functions are non-negative from a sufficiently large threshold onward. That matches operation counts, running time, bytes used, or number of reads/writes.

The notations used are:

- \(f(n)=O(g(n))\): \(f\) has an asymptotic upper bound of a constant times \(g\).
- \(f(n)=\Omega(g(n))\): \(f\) has an asymptotic lower bound of a positive constant times \(g\).
- \(f(n)=\Theta(g(n))\): \(f\) has both an upper bound and a lower bound of the same order as \(g\).

In addition, multiplication, and maximum operations, it is necessary to ensure that the factors in the definition are constants independent of \(n\). If the number of functions varies with \(n\), we must examine that count separately; we cannot automatically apply the rule meant for a fixed number of functions.

## 2. Adding two cost functions

Suppose a program executes two sequential stages. The first stage takes \(f(n)\), and the second stage takes \(g(n)\). The total cost is:

\[
T(n)=f(n)+g(n).
\]

If both stages execute, the cost of one stage does not erase the cost of the other. For non-negative functions, the sum is at least as large as each component:

\[
f(n)+g(n)\geq f(n),\qquad
f(n)+g(n)\geq g(n).
\]

Therefore, the sum has a lower bound at least equal to the larger component. On the other hand, the sum does not exceed twice the larger component:

\[
\boxed{\max(f(n),g(n))
\leq f(n)+g(n)
\leq 2\max(f(n),g(n)).}
\]

Since the factor 2 is a constant, we have:

\[
\boxed{f(n)+g(n)=\Theta(\max(f(n),g(n)))}
\]

for two non-negative functions. This is why when adding a fixed number of cost functions, we usually keep only the fastest-growing function.

### 2.1. Example

Consider:

\[
T(n)=5n^2+8n+12.
\]

When \(n\) is sufficiently large, \(n^2\) is larger than \(n\) and the constant. We can bound:

\[
5n^2\leq T(n)\leq25n^2\quad(n\geq1),
\]

because \(8n\leq8n^2\) and \(12\leq12n^2\). Thus:

\[
T(n)=\Theta(n^2).
\]

The two terms \(8n\) and 12 are still real work of the program. They simply do not determine the growth order when \(n\) is sufficiently large.

### 2.2. Rule for O

If:

\[
f(n)=O(a(n)),\qquad g(n)=O(b(n)),
\]

then:

\[
f(n)+g(n)=O(a(n)+b(n)).
\]

For non-negative functions:

\[
a(n)+b(n)=\Theta(\max(a(n),b(n))),
\]

so we can write:

\[
f(n)+g(n)=O(\max(a(n),b(n))).
\]

In particular, if \(a(n)=O(b(n))\), we have:

\[
f(n)+g(n)=O(b(n)).
\]

This is a common simplification when an algorithm executes multiple stages, but one stage has a larger upper bound than the remaining stages.

### 2.3. Rule for Ω

If \(f(n)=\Omega(a(n))\) and \(g(n)=\Omega(b(n))\), then:

\[
f(n)+g(n)=\Omega(\max(a(n),b(n))).
\]

Indeed, there exist \(c_1,c_2>0\) such that from a sufficiently large threshold onward:

\[
f(n)\geq c_1a(n),\qquad
g(n)\geq c_2b(n).
\]

Let \(c=\min(c_1,c_2)\). Then:

\[
f(n)+g(n)\geq c(a(n)+b(n))
\geq c\max(a(n),b(n)).
\]

If one component already has a lower bound \(\Omega(a(n))\), the sum of non-negative components also has a lower bound \(\Omega(a(n))\).

### 2.4. Rule for Θ

If:

\[
f(n)=\Theta(a(n)),\qquad
g(n)=\Theta(b(n)),
\]

then:

\[
\boxed{f(n)+g(n)=\Theta(\max(a(n),b(n))).}
\]

This result combines the upper bound and lower bound of the sum. It only requires the number of components to be finite and fixed. For a fixed number \(k\) of non-negative functions:

\[
\sum_{i=1}^{k} f_i(n)
=\Theta\left(\max_{1\leq i\leq k}f_i(n)\right).
\]

If each \(f_i\) is only known through a \(\Theta(g_i)\) class, each \(f_i\) can be replaced by \(g_i\) in the maximum expression to determine the growth class.

## 3. Why must the number of terms be fixed?

The rule that a sum is equivalent to the maximum is based on the inequality:

\[
\max_i f_i(n)
\leq \sum_{i=1}^{k}f_i(n)
\leq k\max_i f_i(n).
\]

If \(k\) is a constant, the two sides only differ by a constant factor. If \(k\) depends on \(n\), the factor \(k(n)\) can grow and change the growth class.

For example, there are \(n\) operations, each costing exactly one unit:

\[
\sum_{i=1}^{n}1=n.
\]

Each individual term is \(\Theta(1)\), and their maximum is also \(\Theta(1)\), yet the sum is \(\Theta(n)\). Therefore one cannot replace a sum of \(n\) terms with the maximum of one term and ignore the number of terms.

Another example is:

\[
\sum_{i=1}^{n}i
=1+2+\cdots+n
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

Here the number of terms grows with \(n\); the sum cannot be simplified to just the largest term \(n\).

When analyzing a loop, one must count the total number of times the loop body executes. If there are \(n\) iterations and each iteration has cost \(C(n)\), the sum is usually \(nC(n)\), rather than just the largest cost of a single iteration.

## 4. Multiplying two cost functions

Multiplication appears when the number of times an operation is executed is multiplied by the cost of each execution. For non-negative functions, the multiplication rule for asymptotic bounds takes the form:

If:

\[
f(n)=O(a(n)),\qquad g(n)=O(b(n)),
\]

then:

\[
\boxed{f(n)g(n)=O(a(n)b(n)).}
\]

Similarly, if:

\[
f(n)=\Omega(a(n)),\qquad g(n)=\Omega(b(n)),
\]

then:

\[
f(n)g(n)=\Omega(a(n)b(n)).
\]

Combining both sides, if \(f(n)=\Theta(a(n))\) and \(g(n)=\Theta(b(n))\), we have:

\[
\boxed{f(n)g(n)=\Theta(a(n)b(n)).}
\]

The non-negativity condition is very important when interpreting the product as cost. Both upper-bound and lower-bound coefficients are positive constants, so the product of coefficients remains a positive constant.

### 4.1. Examples of multiplying growth classes

If:

\[
f(n)=\Theta(n),\qquad
g(n)=\Theta(\log n),
\]

then:

\[
f(n)g(n)=\Theta(n\log n).
\]

If both functions are linear:

\[
\Theta(n)\cdot\Theta(n)=\Theta(n^2).
\]

If one function is constant:

\[
\Theta(1)\cdot\Theta(n)=\Theta(n).
\]

### 4.2. Two nested loops

Consider:

~~~text
for i = 1 to n:
    for j = 1 to n:
        xu_ly_mot_buoc()
~~~

The outer loop runs \(n\) times. For each iteration of the outer loop, the inner loop runs \(n\) times. The total number of times the inner body executes is:

\[
n\cdot n=n^2.
\]

If the loop body has cost \(\Theta(1)\), the time is \(\Theta(n^2)\).

If the inner loop runs \(\Theta(\log n)\) times instead of \(n\) times, we have:

\[
\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n).
\]

This multiplication is valid because every outer loop iteration executes a number of inner loop iterations of the same growth order. If the number of inner loop iterations varies with \(i\), the actual sum must be computed.

### 4.3. Function call inside a loop

~~~text
for i = 1 to n:
    tim_kiem_nhi_phan(A, x)
~~~

If each binary search on a sorted array takes \(O(\log n)\) time, and the outer loop executes \(n\) times, the total time is \(O(n\log n)\).

If the search has best case \(O(1)\) and worst case \(O(\log n)\), when analyzing worst-case time we use the worst-case bound for each call. If the calls have different sizes, the costs must be summed according to the size of each call.

## 5. When can iteration counts not be multiplied directly?

Not every nested loop has an iteration count equal to the product of two simple bounds. If the range of the inner loop depends on the outer loop variable, the total number of iterations may be a sum.

Example:

~~~text
for i = 1 to n:
    for j = 1 to i:
        xu_ly_mot_buoc()
~~~

For each \(i\), the inner loop runs \(i\) times. The total number of executions is:

\[
\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

The result is still quadratic, but it must be derived from the sum, not from \(n\) multiplied by a fixed number of inner-loop iterations.

Another example:

~~~text
for i = 1 to n:
    for j = i to n:
        xu_ly_mot_buoc()
~~~

The total number of iterations is:

\[
\sum_{i=1}^{n}(n-i+1)
=n+(n-1)+\cdots+1
=\Theta(n^2).
\]

Practical rule: if each inner loop has the same number of iterations for every outer iteration, multiplication is natural. If the iteration count varies, write the sum first and then simplify.

## 6. Taking the maximum of two functions

The maximum operation appears when the cost is determined by the more expensive branch or when we need a bound covering multiple cases. For two non-negative functions:

\[
\boxed{\max(f(n),g(n))
\leq f(n)+g(n)
\leq2\max(f(n),g(n)).}
\]

Therefore:

\[
f(n)+g(n)=\Theta(\max(f(n),g(n))).
\]

If:

\[
f(n)=\Theta(a(n)),\qquad
g(n)=\Theta(b(n)),
\]

then:

\[
\boxed{\max(f(n),g(n))
=\Theta(\max(a(n),b(n))).}
\]

Example:

\[
\max(n,n\log n)=\Theta(n\log n),
\]

because \(n\log n\) is larger than \(n\) when \(n\) is sufficiently large.

Similarly:

\[
\max(n^2,n\log n)=\Theta(n^2).
\]

The maximum operation does not add the work of the two functions; it selects the larger value at each input size.

## 7. Maximum when analyzing algorithm branches

Suppose an algorithm chooses exactly one of two branches:

~~~text
if dieu_kien:
    nhanh_A()
else:
    nhanh_B()
~~~

If considering a worst-case time bound and inputs can cause either branch to execute, we usually have:

\[
T_{\mathrm{worst}}(n)
=\max(T_A(n),T_B(n))
\]

in the case where each size can produce both types of branches. If input constraints only allow one branch at certain sizes or the cost additionally depends on the data, the set of valid inputs must be identified before taking the maximum.

For example, branch A has cost \(\Theta(n)\), and branch B has cost \(\Theta(n^2)\). If both can occur at size \(n\), the worst-case bound is:

\[
T_{\mathrm{worst}}(n)
=\max(\Theta(n),\Theta(n^2))
=\Theta(n^2).
\]

That does not mean every run takes quadratic time. If the input causes branch A to run, the time can be just linear.

### 7.1. Maximum and worst case

For the set of valid inputs \(\mathcal{I}_n\) of size \(n\), worst-case time is defined as:

\[
T_{\mathrm{worst}}(n)
=\max_{I\in\mathcal{I}_n} C(I),
\]

where \(C(I)\) is the cost on input \(I\). The maximum here is taken over the inputs, not necessarily just the maximum of two source-code branches. A branch might not reach its maximum cost on every piece of data; one must consider the inputs that actually trigger it.

### 7.2. Maximum of bounds

If each case \(i\) has an upper bound \(O(g_i(n))\), then a common upper bound for all cases in a finite set is:

\[
O\left(\max_i g_i(n)\right).
\]

This is how multiple cases are brought under a single common worst-case bound. For a fixed number of cases, the maximum has the same \(\Theta\) class as the sum of the non-negative benchmark functions.

## 8. Sum, product, and maximum in program stages

A program may consist of multiple stages:

1. Reading data.
2. Preprocessing or sorting.
3. Executing the main algorithm.
4. Generating and outputting results.

If the stages run sequentially, the total time is the sum of the times of each stage:

\[
T(n)=T_1(n)+T_2(n)+T_3(n)+T_4(n).
\]

With a fixed number of stages and non-negative costs:

\[
T(n)=\Theta\left(\max_i T_i(n)\right)
\]

if the expressions are considered with appropriate tight-bound relations. When only upper bounds are available, we can use the upper bound of the largest component to bound the sum.

For example, reading an array takes \(\Theta(n)\), sorting takes \(\Theta(n\log n)\), and scanning the result takes \(\Theta(n)\). Total:

\[
T(n)=\Theta(n)+\Theta(n\log n)+\Theta(n)
=\Theta(n\log n).
\]

If a stage is repeated \(r(n)\) times and each iteration takes \(C(n)\), that cost part is usually a product:

\[
T_{\mathrm{lap}}(n)=r(n)C(n),
\]

or a sum if the cost of each iteration varies. Finally, if the program selects one of multiple branches, the worst-case time is determined by the maximum over the feasible branches.

## 9. Asymptotic bounds of sums and products: combined examples

### 9.1. Sum with one dominant component

Consider:

\[
T(n)=3n^2+7n\log n+12n+20.
\]

When \(n\) is sufficiently large:

\[
n\log n=O(n^2),\qquad n=O(n^2),\qquad 1=O(n^2).
\]

On the other hand \(T(n)\geq3n^2\). Therefore:

\[
T(n)=\Theta(n^2).
\]

### 9.2. Product of two iterative stages

Suppose each of \(n\) iterations of an outer loop performs an operation on a tree of height \(\Theta(\log n)\). When each tree operation needs to traverse a path of length proportional to the height, the total time is:

\[
T(n)=\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n).
\]

### 9.3. Maximum of two candidate algorithms

Suppose a bound covering the cost of both options is needed, for example when evaluating the more expensive case that might occur:

\[
f(n)=\Theta(n\log n),\qquad
g(n)=\Theta(n^2).
\]

When taking a bound covering both:

\[
\max(f(n),g(n))=\Theta(n^2).
\]

If in practice only the faster option runs, the appropriate expression might be \(\min(f(n),g(n))\), not the maximum. It is necessary to determine whether the program actually executes both, chooses one branch, or runs them in parallel before formulating the expression.

## 10. Maximum and minimum cannot be substituted arbitrarily

Worst-case analysis usually uses the maximum; best-case analysis usually uses the minimum. These two operations answer different questions.

For example, an algorithm has two branches:

- Branch A takes \(\Theta(n)\).
- Branch B takes \(\Theta(n^2)\).

If both can be triggered:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2),
\]

but if there is an input that triggers branch A and that is the cheapest branch:

\[
T_{\mathrm{best}}(n)=\Theta(n).
\]

One cannot take the maximum and call it best-case time, or take the minimum and call it worst-case time.

If an algorithm selects a branch probabilistically, the expected time needs to be calculated according to the probability of each branch:

\[
\mathbb{E}[T(n)]
=p(n)T_A(n)+(1-p(n))T_B(n).
\]

One cannot replace this expectation expression with the maximum automatically. If \(p(n)\) depends on \(n\), the probability can also affect the growth class of the expected time.

## 11. When functions can be negative or have cancellation

The sum-equals-maximum rules rely on non-negativity. If negative functions are allowed, terms can cancel each other out:

\[
f(n)=n,\qquad g(n)=-n+1.
\]

Then:

\[
f(n)+g(n)=1,
\]

while \(\max(|f(n)|,|g(n)|)=\Theta(n)\). The sum no longer belongs to the same class as the maximum of absolute values because the two components cancel.

Algorithm cost functions are inherently non-negative, so the rules in this lesson usually apply directly. However, intermediate algebraic expressions can contain negative terms. When simplifying, one must check signs, the domain of definition, and the possibility of cancellation before keeping only the largest term.

Example:

\[
f(n)=n^2-n^2+n=n.
\]

One cannot conclude the expression is \(\Theta(n^2)\) just because two quadratic terms initially appeared. Those two terms cancel completely; the remaining term determines the growth class.

A safe approach is to simplify algebraically first, and only then apply bounding rules for non-negative functions.

## 12. Sums of multiple functions and number of parameters

In problems with multiple parameters, we can have:

\[
T(n,m)=\Theta(n+m).
\]

It is not always appropriate to replace this expression with \(\Theta(\max(n,m))\) without stating the reason. For two non-negative parameters:

\[
\max(n,m)\leq n+m\leq2\max(n,m),
\]

so in fact the two expressions belong to the same \(\Theta\) class. However, keeping \(n+m\) can communicate more clearly that the algorithm processes both parts of the data.

For example, a graph traversal algorithm using an adjacency list takes \(O(V+E)\) time. One can write \(O(\max(V,E))\) in terms of growth order with two non-negative parameters, but writing \(O(V+E)\) is usually more useful because it indicates the work comes from both vertices and edges.

If there is a number of parameters or components growing with the input, that factor needs to be kept. For example, the total cost of \(k(n)\) stages, each costing \(f(n)\), is:

\[
T(n)=k(n)f(n).
\]

If \(k(n)=n\) and \(f(n)=\Theta(\log n)\), the sum is \(\Theta(n\log n)\). The number of stages must not be treated as a constant when it grows with \(n\).

## 13. Procedure for combining cost expressions

When analyzing a program with multiple parts, follow this sequence:

1. **Divide the program into parts:** identify sequential stages, loops, repeated calls, and conditional branches.
2. **Write the cost of each part:** use appropriate parameters, such as \(n,m,V,E\), and state the case under consideration.
3. **Choose the right combination operation:** add for sequential stages; multiply when work of uniform cost is repeated a known number of times; take the maximum for the worst-case bound over feasible choices.
4. **If the iteration count varies, write a sum:** do not replace a sum with a product if the inner iteration count depends on the outer variable.
5. **Simplify non-negative functions:** use the sum and maximum inequalities, after verifying the number of components is fixed.
6. **Multiply bounds when appropriate:** if the number of iterations is \(O(r(n))\) and each iteration costs \(O(C(n))\), the total upper bound is \(O(r(n)C(n))\).
7. **Retain counts that grow with the input:** loop counts, branch counts, or stage counts that depend on \(n\) must not be dropped like constants.
8. **Check signs and cancellation:** the final cost expression must be non-negative; simplify algebraically before applying the maximum rule.
9. **Report the appropriate bound:** distinguish upper bound, lower bound, and tight bound; do not turn an \(O\) bound into a \(\Theta\) conclusion if a lower bound is missing.

## 14. Common mistakes

- **Adding \(\Theta\) classes by adding exponents:** \(\Theta(n)+\Theta(n^2)\) is \(\Theta(n^2)\), not \(\Theta(n^3)\).
- **Multiplying the costs of sequential stages:** two stages running once each usually have a total cost equal to their sum, not their product.
- **Using maximum for work that actually must be added:** if the program executes both stages, the costs must be added; maximum is just a way to simplify the growth order for a fixed number of non-negative components.
- **Dropping a number of terms that grows with \(n\):** the sum of \(n\) constant terms has cost \(\Theta(n)\), not \(\Theta(1)\).
- **Multiplying loop counts when the range varies:** an inner loop running from 1 to \(i\) requires the sum \(\sum_i i\), not by default \(n\) times a fixed \(n\) iterations.
- **Using maximum to describe average-case time:** expected time requires probability weights, not just picking the most expensive branch.
- **Forgetting the non-negativity condition:** negative terms can cancel; algebraic simplification must be done before using the sum-maximum rule.
- **Multiplying bounds from different models:** one must ensure the functions describe the same parameter and the coefficients are valid constants.
- **Concluding Θ from a single O bound:** to obtain \(\Theta\), both an upper bound and a lower bound of the same order are required.

## 15. Self-check

**Question 1.** For two non-negative functions \(f(n)\) and \(g(n)\), what relationship holds between their sum and their maximum?

**Answer:** \(\max(f,g)\leq f+g\leq2\max(f,g)\), so \(f+g=\Theta(\max(f,g))\).

**Question 2.** Simplify \(\Theta(n)+\Theta(n\log n)+\Theta(1)\).

**Answer:** \(\Theta(n\log n)\), because \(n\log n\) grows faster than \(n\) and a constant.

**Question 3.** If \(f(n)=\Theta(n)\) and \(g(n)=\Theta(\log n)\), what is the class of the product \(f(n)g(n)\)?

**Answer:** \(\Theta(n\log n)\), by the rule for multiplying two non-negative functions with tight bounds.

**Question 4.** An outer loop runs \(n\) times; each time the inner loop runs \(\log n\) times. If the inner body has constant cost, what is the total time?

**Answer:** \(\Theta(n\log n)\), because the number of outer iterations is multiplied by the number of inner iterations per outer iteration.

**Question 5.** Why is the sum \(1+1+\cdots+1\) consisting of \(n\) terms not \(\Theta(1)\)?

**Answer:** Because the number of terms grows with \(n\); the sum equals \(n\), so it belongs to \(\Theta(n)\). The sum-equals-maximum rule only applies directly to a fixed number of terms.

**Question 6.** An algorithm has two feasible branches, one \(\Theta(n)\) and the other \(\Theta(n^2)\). What is the worst-case time bound?

**Answer:** \(\Theta(n^2)\), if at each size there is a valid input that triggers the quadratic branch.

**Question 7.** Why can we not use the maximum instead of the expected time for an algorithm with random branches?

**Answer:** Expected time is the sum of each branch's cost multiplied by its probability of occurring. The maximum only describes the most expensive branch and usually corresponds to worst-case analysis.

**Question 8.** When can the sum of two expressions with high-order terms not be simplified by just keeping the initial largest term?

**Answer:** When there are negative terms that cancel each other out. One must simplify algebraically and check signs before applying rules for non-negative cost functions.

## Conclusion

For a fixed number of non-negative cost functions, the sum has the same growth class as the largest function; the product of functions with \(O\), \(\Omega\), or \(\Theta\) bounds can be handled by multiplying the corresponding benchmark functions. The maximum operation usually describes the most expensive branch or worst-case bound, while sequential stages must be added and repeated work must be computed via a product or a sum depending on the iteration counts. These rules require non-negative functions, fixed coefficients, and a controlled number of components. When the number of terms depends on \(n\), cancellation is possible, or separate probabilities exist, the structure of the expression must be preserved until the appropriate simplification is justified.
