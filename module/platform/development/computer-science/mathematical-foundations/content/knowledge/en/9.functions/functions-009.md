# Monotonic functions and order preservation

A function does not only transform an input value into an output value. A function can also preserve order, reverse order, or follow no fixed direction of variation. These behaviors are studied using the concept of **monotonicity**.

If the output does not decrease as the input increases, the function is monotonically increasing. If the output does not increase as the input increases, the function is monotonically decreasing. When the inequality is always strict, we have strictly increasing or strictly decreasing monotonicity. These concepts help describe the structure of a function, prove injectivity, analyze solutions, and design search algorithms.

In computer science, order relations appear in sorting data, binary search, index processing, version comparison, and dataflow analysis. Order-preserving functions allow us to deduce that sorted inputs produce ordered outputs; order-reversing functions help understand transformations that flip the direction of comparison.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After this lesson, learners can:

- Define monotonically increasing, decreasing, and strict variants of functions.
- Interpret monotonicity as preserving or reversing an order relation.
- Check monotonicity using the definition, value tables, graphs, and derivatives.
- Deduce injectivity and the monotonicity direction of inverse and composite functions.
- Recognize the role of the domain and the order on the domain and codomain.
- Apply monotonicity to binary search, sorting, set operations, and program analysis.

## 1. Order on a set

To say whether a function increases or decreases, we first need to know how to compare input elements and output elements. That comparison is described by an **order relation**.

### 1.1. Total order and partial order

A relation \(\preceq\) on a set \(A\) is a partial order if it has three properties:

- **Reflexivity:** \(a\preceq a\) for all \(a\in A\).
- **Antisymmetry:** if \(a\preceq b\) and \(b\preceq a\), then \(a=b\).
- **Transitivity:** if \(a\preceq b\) and \(b\preceq c\), then \(a\preceq c\).

If in addition to the three properties above, every pair \(a,b\in A\) is comparable, meaning \(a\preceq b\) or \(b\preceq a\), then it is a **total order**.

Examples:

- The relation \(\leq\) on real numbers is a total order.
- The inclusion relation \(\subseteq\) on the power set \(\mathcal{P}(U)\) is a partial order. Two sets \(A\) and \(B\) can be incomparable if \(A\not\subseteq B\) and \(B\not\subseteq A\).

When working with real numbers, we usually use the symbol \(\leq\). For sets or abstract structures, \(\preceq\) can be used to emphasize that the order is not necessarily the usual numerical order.

### 1.2. Functions between two ordered sets

Suppose \(X\) and \(Y\) are two ordered sets, with order relations \(\preceq_X\) and \(\preceq_Y\), respectively. A function:

\[
f:X\to Y
\]

takes elements from \(X\) and returns elements of \(Y\).

We say the function is **order-preserving** if:

\[
x_1\preceq_X x_2
\Rightarrow
f(x_1)\preceq_Y f(x_2).
\]

We say the function is **order-reversing** if:

\[
x_1\preceq_X x_2
\Rightarrow
f(x_1)\succeq_Y f(x_2),
\]

where \(y_1\succeq_Y y_2\) means \(y_2\preceq_Y y_1\).

For real-valued functions \(f:D\to\mathbb{R}\), this is precisely the basis of the concepts of monotonically increasing and monotonically decreasing.

## 2. Definition of monotonic functions

Let \(D\subseteq\mathbb{R}\) and \(f:D\to\mathbb{R}\). The following definitions compare every pair \(x_1,x_2\in D\) satisfying \(x_1<x_2\).

### 2.1. Monotonically increasing and strictly increasing

A function \(f\) is **monotonically increasing** (nondecreasing) if:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)\leq f(x_2)
}
\]

A function \(f\) is **strictly increasing** if:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)<f(x_2)
}
\]

For a nondecreasing function, a larger input does not make the output smaller; two outputs may be equal. For a strictly increasing function, a larger input always produces a strictly larger output.

Examples:

- \(f(x)=2x+1\) is strictly increasing on \(\mathbb{R}\).
- \(g(x)=x^2\) is increasing on \([0,+\infty)\).
- \(h(x)=5\) is both nondecreasing and nonincreasing on any domain, yet neither strictly increasing nor strictly decreasing if the domain has at least two elements.

### 2.2. Monotonically decreasing and strictly decreasing

A function \(f\) is **monotonically decreasing** (nonincreasing) if:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)\geq f(x_2)
}
\]

A function \(f\) is **strictly decreasing** if:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)>f(x_2)
}
\]

Examples:

- \(f(x)=-3x+2\) is strictly decreasing on \(\mathbb{R}\).
- \(g(x)=-x^2\) is decreasing on \([0,+\infty)\).
- The constant function \(h(x)=5\) is nonincreasing and nondecreasing in the non-strict sense.

### 2.3. Comparison table

| Function type | Condition when \(x_1<x_2\) | Meaning |
|---|---|---|
| Nondecreasing | \(f(x_1)\leq f(x_2)\) | Output does not decrease |
| Strictly increasing | \(f(x_1)<f(x_2)\) | Output always increases |
| Nonincreasing | \(f(x_1)\geq f(x_2)\) | Output does not increase |
| Strictly decreasing | \(f(x_1)>f(x_2)\) | Output always decreases |

In some references, the words "increasing" and "decreasing" are used inconsistently: some use "increasing" for the strict case, others for the nondecreasing case. Therefore, when reading a theorem or problem statement, check the inequality sign used rather than relying only on the name.

## 3. The domain determines monotonicity

Monotonicity is a property of a function **on a specific domain**. The same formula can be monotonic on one domain yet not monotonic on another.

### 3.1. Example: the squaring function

Consider:

\[
f(x)=x^2.
\]

On \(\mathbb{R}\), the function is not monotonic in either direction. Specifically, to refute being nondecreasing, consider:

\[
-2<-1
\]

yet:

\[
f(-2)=4>1=f(-1),
\]

so the function cannot be nondecreasing. To refute being nonincreasing, consider:

\[
0<2
\]

yet:

\[
f(0)=0<4=f(2),
\]

so the function cannot be nonincreasing. Thus \(x^2\) is not monotonic on all of \(\mathbb{R}\).

On the domain \((-\infty,0]\), the function \(x^2\) is strictly decreasing. If \(x_1<x_2\leq0\), then \(-x_1>-x_2\geq0\), so:

\[
x_1^2=(-x_1)^2>(-x_2)^2=x_2^2.
\]

On the domain \([0,+\infty)\), the function is strictly increasing. If \(0\leq x_1<x_2\), then:

\[
x_2^2-x_1^2=(x_2-x_1)(x_2+x_1)>0.
\]

Thus the same formula \(x^2\) is strictly decreasing on the negative half-line and strictly increasing on the non-negative half-line.

### 3.2. Example: a rational function

Consider:

\[
f(x)=\frac{1}{x},\qquad D=\mathbb{R}\setminus\{0\}.
\]

The function is strictly decreasing on each interval \((-\infty,0)\) and \((0,+\infty)\), yet is not monotonic across the entire domain \(D\) in a single direction. For instance:

\[
-1<1,\qquad f(-1)=-1<1=f(1),
\]

shows it cannot be decreasing on the entire domain; meanwhile:

\[
1<2,\qquad f(1)=1>\frac12=f(2),
\]

shows it cannot be increasing on the entire domain.

When a domain is split into multiple intervals by points where the function is undefined, one must check each interval separately as well as the relationship between components of the domain if wanting to draw a conclusion on the entire domain.

### 3.3. Constant functions

If \(f(x)=c\) for all \(x\in D\), then for all \(x_1<x_2\):

\[
f(x_1)=c=f(x_2).
\]

Therefore, a constant function is both nondecreasing and nonincreasing. If \(D\) has at least two elements, a constant function is neither strictly increasing nor strictly decreasing.

This is an important example for distinguishing non-strict inequalities from strict inequalities.

## 4. How to check monotonicity using the definition

The definition is the most general tool. To prove a function is increasing on \(D\), take two arbitrary elements \(x_1,x_2\in D\) with \(x_1<x_2\), and prove \(f(x_1)\leq f(x_2)\).

### 4.1. Proving a function is increasing

Consider:

\[
f(x)=3x-4,\qquad D=\mathbb{R}.
\]

Take arbitrary \(x_1,x_2\in\mathbb{R}\) and suppose \(x_1<x_2\). Then:

\[
\begin{aligned}
f(x_2)-f(x_1)
&=(3x_2-4)-(3x_1-4)\\
&=3(x_2-x_1)\\
&>0.
\end{aligned}
\]

It follows that \(f(x_1)<f(x_2)\). Thus \(f\) is strictly increasing on \(\mathbb{R}\).

### 4.2. Proving a function is decreasing

Consider:

\[
g(x)=7-2x,\qquad D=\mathbb{R}.
\]

For \(x_1<x_2\):

\[
\begin{aligned}
g(x_2)-g(x_1)
&=(7-2x_2)-(7-2x_1)\\
&=-2(x_2-x_1)\\
&<0.
\end{aligned}
\]

Hence \(g(x_2)<g(x_1)\), so \(g\) is strictly decreasing on \(\mathbb{R}\).

### 4.3. Proving via algebraic manipulation

For polynomial or rational functions, one can examine the difference:

\[
f(x_2)-f(x_1).
\]

If this expression is always non-negative when \(x_1<x_2\), the function is nondecreasing. If always positive, the function is strictly increasing. Similarly, a non-positive or negative sign yields nonincreasing or strictly decreasing.

Another approach is comparing \(f(x_1)\) and \(f(x_2)\) directly, though reducing to the difference often makes the factor \(x_2-x_1\) stand out clearly.

## 5. Checking using derivatives

For a real-valued function differentiable on an interval, the derivative provides a convenient criterion to determine monotonicity.

Suppose \(f\) is differentiable on an interval \(I\). Then:

- If \(f'(x)\geq0\) at every point in the interval, \(f\) is nondecreasing on \(I\).
- If \(f'(x)\leq0\) at every point in the interval, \(f\) is nonincreasing on \(I\).
- If \(f'(x)>0\) at every point in the interval, \(f\) is strictly increasing on \(I\).
- If \(f'(x)<0\) at every point in the interval, \(f\) is strictly decreasing on \(I\).

These conclusions rely on the mean value theorem: for \(a<b\) in the interval, there exists \(c\in(a,b)\) such that:

\[
f(b)-f(a)=f'(c)(b-a).
\]

Since \(b-a>0\), the sign of the difference \(f(b)-f(a)\) is determined by the sign of the derivative at \(c\).

### 5.1. Example using derivatives

Consider:

\[
f(x)=x^3-3x.
\]

We have:

\[
f'(x)=3x^2-3=3(x-1)(x+1).
\]

Examine the sign of the derivative:

- \(f'(x)>0\) when \(x<-1\) or \(x>1\).
- \(f'(x)<0\) when \(-1<x<1\).
- \(f'(x)=0\) at \(x=-1\) and \(x=1\).

Therefore:

- \(f\) is increasing on \((-\infty,-1]\).
- \(f\) is decreasing on \([-1,1]\).
- \(f\) is increasing on \([1,+\infty)\).

Points where the derivative is zero are points to inspect when partitioning intervals of monotonicity; the mere fact that the derivative is zero at a point is not enough to conclude the function changes direction at that point.

### 5.2. A zero derivative at a point does not rule out strict monotonicity

Consider:

\[
f(x)=x^3.
\]

We have:

\[
f'(x)=3x^2\geq0
\]

and \(f'(0)=0\). Even though the derivative is 0 at \(x=0\), the function is still strictly increasing on \(\mathbb{R}\). Indeed, if \(x_1<x_2\), then:

\[
x_2^3-x_1^3
=(x_2-x_1)(x_2^2+x_1x_2+x_1^2)>0.
\]

Hence, the condition \(f'(x)>0\) at every point is a simple sufficient condition to prove strict increasingness, but not a necessary condition.

### 5.3. Limitations of the derivative criterion

- One must examine the exact interval on which the function is differentiable.
- If the domain has discontinuities or is split into multiple intervals, one must not deduce global monotonicity solely from the sign of the derivative on one component.
- A sign change in the derivative usually indicates the function changes direction, yet one must check specific intervals and boundary points.
- If the function is not differentiable, monotonicity can still be proved using the definition or algebraic manipulation.

For example, \(f(x)=|x|\) is not differentiable at 0 yet is decreasing on \((-\infty,0]\) and increasing on \([0,+\infty)\).

## 6. Properties deduced from monotonicity

Monotonicity yields many useful results regarding solutions, injectivity, and function behavior.

### 6.1. A strictly increasing or strictly decreasing function is injective

A function \(f:D\to Y\) is **injective** if:

\[
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

If \(f\) is strictly increasing on a totally ordered domain, then for \(x_1<x_2\), we have \(f(x_1)<f(x_2)\). Thus two different inputs cannot have the same output. A strictly decreasing function follows the same argument.

Therefore:

\[
\boxed{
f\text{ is strictly monotonic}
\Rightarrow f\text{ is injective}
}
\]

Conversely, an injective function is not necessarily monotonic. For example, the function on the ordered set \(D=\{1,2,3\}\) given by:

\[
f(1)=2,\quad f(2)=1,\quad f(3)=3
\]

is injective yet neither increasing nor decreasing.

A nondecreasing function is also not necessarily injective: a constant function is a simple example, as multiple inputs can produce the same output.

### 6.2. Solutions of an equation with a strictly monotonic function

If \(f\) is strictly increasing or strictly decreasing on \(D\), the equation:

\[
f(x)=c
\]

has at most one solution in \(D\).

Indeed, if there were two solutions \(x_1\ne x_2\), assume \(x_1<x_2\). Strict monotonicity forces \(f(x_1)\ne f(x_2)\), contradicting that both equal \(c\).

This result does not assert that the equation always has a solution. It only states that if a solution exists, that solution is unique.

### 6.3. Monotonicity does not guarantee continuity

A monotonic function may be discontinuous. Consider the function:

\[
f(x)=
\begin{cases}
0 & x<0,\\
1 & x\geq0.
\end{cases}
\]

The function is nondecreasing on \(\mathbb{R}\), yet discontinuous at \(x=0\). Thus, one must not infer continuity from monotonicity alone.

## 7. Composite functions and inverse functions

The monotonicity of component functions can help determine the monotonicity of a composition and an inverse.

### 7.1. Monotonicity of a composite function

Given two functions \(f\) and \(g\) such that the composition \(g\circ f\) is defined:

| Function \(f\) | Function \(g\) | Composition \(g\circ f\) |
|---|---|---|
| Nondecreasing | Nondecreasing | Nondecreasing |
| Nondecreasing | Nonincreasing | Nonincreasing |
| Nonincreasing | Nondecreasing | Nonincreasing |
| Nonincreasing | Nonincreasing | Nondecreasing |

If both component functions are strictly monotonic in the corresponding directions, the result of the composition is also strict in the direction shown in the table.

Example:

- \(f(x)=2x+1\) is strictly increasing.
- \(g(y)=-y+4\) is strictly decreasing.

Then:

\[
(g\circ f)(x)=-(2x+1)+4=3-2x
\]

is a strictly decreasing function.

An increasing function combined with a decreasing function reverses the order direction; reversing direction twice restores the increasing direction.

### 7.2. Inverse of a strictly monotonic function

If \(f\) is strictly monotonic on \(D\), then \(f\) is injective and has an inverse function on the image \(f(D)\).

- If \(f\) is strictly increasing, \(f^{-1}\) is also strictly increasing.
- If \(f\) is strictly decreasing, \(f^{-1}\) is also strictly decreasing.

For example, \(f(x)=2x+3\) is strictly increasing on \(\mathbb{R}\). Its inverse function is:

\[
f^{-1}(y)=\frac{y-3}{2},
\]

which is also strictly increasing.

For \(g(x)=-2x+1\), the inverse function:

\[
g^{-1}(y)=\frac{1-y}{2}
\]

is strictly decreasing, having the same monotonicity direction as \(g\).

Note that the inverse function has domain equal to the image \(f(D)\). If the original function is not injective, the inverse function does not exist as a function on the entire image in the usual sense.

## 8. Operations and transformations that preserve order

Some algebraic transformations preserve or reverse the direction of inequalities. This is another perspective on monotonicity.

### 8.1. Multiplying by a constant

With \(a<b\):

- If \(c>0\), then \(ac<bc\): multiplying by a positive number preserves direction.
- If \(c<0\), then \(ac>bc\): multiplying by a negative number reverses direction.
- If \(c=0\), the two results are equal.

This corresponds to the function \(f(x)=cx\): strictly increasing when \(c>0\), strictly decreasing when \(c<0\), and constant when \(c=0\).

### 8.2. Adding the same number

If \(a<b\), then for all \(c\):

\[
a+c<b+c.
\]

The function \(f(x)=x+c\) is strictly increasing on \(\mathbb{R}\), so adding the same number preserves order.

### 8.3. Squaring

One cannot square both sides of an arbitrary inequality without checking signs. The function \(f(x)=x^2\) is not monotonic on all of \(\mathbb{R}\), yet is increasing on \([0,+\infty)\).

Therefore, if \(0\leq a<b\), we have \(a^2<b^2\). If negative numbers are allowed, the original relation may not be preserved. For instance \(-3<-2\), yet \(9>4\).

### 8.4. Logarithmic and exponential functions

For a base \(a>1\), both \(a^x\) and \(\log_a x\) are strictly increasing on their respective domains. Therefore:

\[
x_1<x_2\Rightarrow a^{x_1}<a^{x_2}
\]

and:

\[
0<y_1<y_2\Rightarrow \log_a y_1<\log_a y_2.
\]

For \(0<a<1\), both \(a^x\) and \(\log_a x\) are strictly decreasing. When using logarithms to transform inequalities, one must determine the base and domain before keeping or reversing the inequality direction.

## 9. Monotonicity of functions on partially ordered sets

The concept of monotonicity is not restricted to real-valued functions. It also applies to functions between partially ordered sets.

Let \(X,Y\) be ordered sets. A function \(f:X\to Y\) is **order-preserving** (monotonic with respect to order) if:

\[
x\preceq_X y\Rightarrow f(x)\preceq_Y f(y).
\]

In this case, not every pair of elements in \(X\) has to be comparable. We only require that the function preserve existing order relations.

### 9.1. Example on power sets

Given a universal set \(U\), consider the power set \(\mathcal{P}(U)\) with inclusion order \(\subseteq\).

For a fixed set \(C\subseteq U\), define:

\[
f(A)=A\cup C.
\]

If \(A\subseteq B\), then:

\[
A\cup C\subseteq B\cup C.
\]

Therefore \(f\) preserves the inclusion order.

Conversely, the complement function:

\[
g(A)=U\setminus A
\]

reverses the inclusion order. If \(A\subseteq B\), then:

\[
U\setminus B\subseteq U\setminus A.
\]

For example, with \(U=\{1,2,3\}\), \(A=\{1\}\), \(B=\{1,2\}\), we have \(A\subseteq B\), yet:

\[
g(A)=\{2,3\},\qquad g(B)=\{3\},
\]

and \(g(B)\subseteq g(A)\).

### 9.2. Application in dataflow analysis

In static program analysis, abstract states can be ordered by amount of information or set of known properties. State transition functions often need to be order-preserving so that propagating information does not contradict the ordering between states.

A monotonic function on a finite lattice can support iterative fixed-point computation. If we start from the least element \(\bot\) and iterate:

\[
x_{n+1}=F(x_n),
\]

with \(F\) monotonic and \(\bot\preceq F(\bot)\), the sequence of states is nondecreasing. On a finite lattice of finite height, this ascending process must terminate in finitely many steps upon reaching a fixed point.

This is a foundational idea in many dataflow analysis, constraint propagation, and lattice computation methods. The monotonicity condition combined with finite structure helps control iteration.

## 10. Applications in algorithms

### 10.1. Binary search and monotonic predicates

A Boolean predicate \(P(i)\) over sorted indices is monotonic if once its value transitions from false to true it never turns back to false. Common pattern:

\[
F,F,\ldots,F,T,T,\ldots,T.
\]

We need to find the first index where \(P(i)=T\). Because the true region forms a contiguous suffix, binary search can be used instead of checking every index sequentially.

For example, given an ascending array:

\[
A=[2,4,7,9,12,15].
\]

Consider the predicate:

\[
P(i): A[i]\geq9.
\]

With 0-based indexing, the values of the predicate are:

\[
F,F,F,T,T,T.
\]

Binary search can find the first position satisfying \(P\) in \(O(\log n)\) checks, provided the predicate is monotonic over the index domain.

Another example is finding the minimum value of a parameter \(k\) such that a resource condition is satisfied. If as \(k\) increases, once the condition becomes true it remains true thereafter, we can find the transition boundary by binary searching on the answer.

### 10.2. Sorting and key transformations

If a function \(f\) is increasing on the key domain, applying \(f\) to each key in a sorted sequence preserves nondecreasing order:

\[
x_1\leq x_2\leq\cdots\leq x_n
\]

implies:

\[
f(x_1)\leq f(x_2)\leq\cdots\leq f(x_n).
\]

If \(f\) is decreasing, the order reverses. This property is useful when transforming keys for sorting, ranking, or comparing data.

For example, changing a score \(x\) to \(100-x\) reverses the order: higher scores produce lower transformed values. Therefore, sorting ascending by the new value corresponds to sorting descending by the original score.

### 10.3. Complexity analysis

When comparing growth functions, we usually consider the domain \(n\) to be non-negative or positive integers. Functions such as \(n\), \(n\log n\), \(n^2\), and \(2^n\) exhibit increasing behavior on suitable domains.

Monotonicity helps compare values at different input sizes and establish bounds. For instance, for \(n\geq2\), we have \(\log_2 n\geq1\), so:

\[
n\leq n\log_2 n.
\]

However, the ordering between two functions may depend on the domain. When proving an asymptotic bound, one must state the threshold \(n_0\) from which the inequality holds, rather than assuming it holds for all small values.

### 10.4. Indexing and data queries

Databases often store indices by ordered keys. If keys are transformed by an increasing function, the relative order of records is preserved; if a decreasing function is used, the order is reversed.

A non-monotonic function can cause output values to lose their order relative to the inputs. In that case, one cannot rely on the order of the original data to infer the order after transformation without additional checks.

## 11. Procedure for testing monotonicity

When encountering a problem asking to determine whether a function is monotonic, you can follow this sequence:

1. **Determine the domain:** is the function considered on its entire domain or only on an interval?
2. **Determine the order:** do the domain and codomain use \(\leq\), \(\subseteq\), or another order relation?
3. **Read the definition carefully:** distinguish \(\leq\), \(<\), \(\geq\), and \(>\).
4. **Choose a method:** use the definition, take differences, use derivatives, or use order-preservation arguments.
5. **Partition the domain if needed:** find points of discontinuity, points where the derivative is zero, or points where the derivative is undefined.
6. **Verify the conclusion on the right domain:** results on individual intervals do not automatically become a conclusion on the union of those intervals.
7. **State appropriate consequences:** if the function is strictly monotonic, one can deduce injectivity and that the equation \(f(x)=c\) has at most one solution.

When using derivatives, build a sign chart instead of merely computing the derivative and concluding. When using the definition, take two arbitrary inputs in the proper order and prove the output inequality.

## 12. Common misconceptions

**Confusing nondecreasing with strictly increasing.** A constant function is nondecreasing yet not strictly increasing. Check the inequality sign in the definition.

**Ignoring the domain.** The function \(x^2\) is not monotonic on \(\mathbb{R}\), yet is increasing on \([0,+\infty)\) and decreasing on \((-\infty,0]\).

**Assuming a monotonic function must be continuous.** A nondecreasing step function can still be discontinuous.

**Assuming a zero derivative at a point means the function loses strict monotonicity.** The function \(x^3\) is strictly increasing even though its derivative is 0 at 0.

**Assuming injectivity implies monotonicity.** Injectivity only requires different outputs for different inputs; the order of outputs can still change without following a single direction.

**Squaring inequalities without checking signs.** The squaring function is not increasing on all real numbers, so one needs non-negative conditions on both sides before using order preservation.

**Applying binary search when the predicate is not monotonic.** If true and false values alternate, half of the search space cannot be discarded based on a single check as in standard binary search.

**Generalizing a result from one interval to the entire domain.** If a function is increasing on separate intervals, one must still check the relation between intervals before concluding it is increasing on the entire domain.

## 13. Self-check exercises

**Exercise 1 — Classification.** For each function, determine its monotonicity on the stated domain:

- \(f(x)=4x-7\), \(D=\mathbb{R}\).
- \(g(x)=-x+5\), \(D=\mathbb{R}\).
- \(h(x)=x^2\), \(D=[0,+\infty)\).
- \(k(x)=x^2\), \(D=\mathbb{R}\).
- \(m(x)=3\), \(D=\mathbb{R}\).

**Exercise 2 — Proof by definition.** Prove that \(f(x)=5-4x\) is strictly decreasing on \(\mathbb{R}\).

**Exercise 3 — Domain.** Explain why \(f(x)=x^2\) is strictly increasing on \([0,+\infty)\) yet not increasing on all of \(\mathbb{R}\).

**Exercise 4 — Derivatives.** Find the intervals of monotonicity of:

\[
f(x)=x^3-3x.
\]

**Exercise 5 — Injectivity.** Prove that a strictly increasing function on a totally ordered domain is injective. Does injectivity imply strictly increasing?

**Exercise 6 — Composite function.** Given \(f(x)=2x+1\), \(g(x)=4-x\), determine the monotonicity of \(g\circ f\).

**Exercise 7 — Inverse function.** Given \(f(x)=3x-6\) on \(\mathbb{R}\), find its inverse function and determine its monotonicity direction.

**Exercise 8 — Partial order.** On \(\mathcal{P}(U)\), with fixed \(C\subseteq U\), prove that \(f(A)=A\cup C\) preserves inclusion order.

**Exercise 9 — Binary search.** An ascending array contains integers. For the predicate \(P(i): A[i]\geq t\), explain why the values of \(P\) by index take the form of a sequence of false followed by true.

**Exercise 10 — Detecting a flawed assumption.** A binary search algorithm is applied to an unsorted array. Why can the monotonicity of the comparison predicate fail to hold, and why can discarding half of the search domain lose the solution?

**Suggested answers:**

1. \(f\) is strictly increasing; \(g\) is strictly decreasing; \(h\) is strictly increasing on the non-negative domain; \(k\) is not monotonic on all of \(\mathbb{R}\); \(m\) is both nondecreasing and nonincreasing, but not strictly.
2. For \(x_1<x_2\), \(f(x_2)-f(x_1)=-4(x_2-x_1)<0\). Thus \(f(x_2)<f(x_1)\).
3. On the non-negative domain, \(x_2^2-x_1^2=(x_2-x_1)(x_2+x_1)>0\) when \(0\leq x_1<x_2\). On all of \(\mathbb{R}\), choosing \(-2<-1\) gives \(f(-2)=4>1=f(-1)\), so the function is not increasing.
4. \(f'(x)=3(x-1)(x+1)\). The function is increasing on \((-\infty,-1]\), decreasing on \([-1,1]\), and increasing on \([1,+\infty)\).
5. If \(x_1\ne x_2\), assume \(x_1<x_2\); strict increasingness gives \(f(x_1)<f(x_2)\), so they cannot have equal outputs. Injectivity does not imply monotonicity; the permutation \(f(1)=2,f(2)=1,f(3)=3\) on \(\{1,2,3\}\) is an example.
6. \((g\circ f)(x)=4-(2x+1)=3-2x\), so it is strictly decreasing.
7. \(f^{-1}(y)=(y+6)/3\), strictly increasing, same direction as \(f\).
8. If \(A\subseteq B\), every element in \(A\cup C\) belongs to \(B\cup C\), so \(A\cup C\subseteq B\cup C\).
9. Because \(A\) is ascending, once an element at index \(i\) is greater than or equal to \(t\), every element at a larger index is also greater than or equal to \(t\). Hence the predicate has the form of a false prefix and a true suffix.
10. On an unsorted array, an element greater than or equal to \(t\) does not guarantee that elements after it also satisfy the condition. The predicate can switch back and forth between true and false, so discarding half of the domain may discard the element being searched for.

## 14. Learning conclusion

Monotonic functions are defined by how a function interacts with the order relations on its domain and codomain. A nondecreasing function preserves order in the weak sense; a strictly increasing function preserves order with strict inequalities; nonincreasing and strictly decreasing functions reverse order at the corresponding two levels.

The domain is an inseparable part of a monotonicity conclusion. A formula can increase on one interval, decrease on another, or fail to be monotonic across the whole domain. Definitions, algebraic manipulation, and derivatives are tools to verify this property; strict monotonicity also leads to injectivity, uniqueness of solutions, and rules for inverse functions.

In computer science, monotonic relations help determine when binary search can be used, preserve order when transforming keys, and guarantee that iterative processes on ordered structures progress consistently. When applying these ideas, clearly state the domain, order relation, and inequality direction before reasoning.
