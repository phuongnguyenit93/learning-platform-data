# Repeated expansion and determining the number of levels

When analyzing a recursive algorithm, we often encounter a recurrence relation that describes the running time as a function of the input size. Repeated expansion is the method of substituting a recursive call with its own recurrence relation multiple times, until all subproblems reach a base case. This approach shows how many levels of recursion the algorithm executes, how much work each level handles, and how the total cost is formed.

In algorithm analysis, the result needs to explain the growth of time with respect to input size. Therefore, we must distinguish recursion depth, the number of calls at a level, and the total cost at that level. These three quantities are related but not identical.

## 1. Learning objectives

After this lesson, you will be able to:

- Convert a recurrence relation into repeated expansion steps.
- Determine the stopping condition and the required number of expansions.
- Distinguish the number of levels, recursion depth, number of subproblems, and number of recursive calls.
- Write the total cost by level and the cost at the base cases.
- Use expansion to analyze recurrences that divide the input, reduce the input by a fixed amount, and reduce by a varying ratio.
- Check the result by examining small input cases and comparing with the structure of the algorithm.

## 2. Recurrence relations and the idea of expansion

An algorithm can solve a problem of size \(n\) by:

1. Performing a certain amount of direct work.
2. Making recursive calls to solve one or more smaller subproblems.
3. Combining the results and returning.

For an algorithm that generates \(a\) subproblems, each of size approximately \(n/b\), a common model is:

\[
T(n)=aT(n/b)+f(n), \qquad n>n_0.
\]

Where:

- \(T(n)\) is the running time on an input of size \(n\).
- \(a\) is the number of subproblems at each call, typically a positive integer constant.
- \(b>1\) is the size reduction factor.
- \(f(n)\) is the direct cost of a call at size \(n\), excluding the time of the child calls.
- \(n_0\) is the base-case threshold. When \(n\le n_0\), the algorithm stops recursing and has base cost \(T(n)\).

To expand, we replace \(T(n/b)\) with the corresponding recurrence relation:

\[
\begin{aligned}
T(n)
&=aT(n/b)+f(n)\\
&=a\left(aT(n/b^2)+f(n/b)\right)+f(n)\\
&=a^2T(n/b^2)+a f(n/b)+f(n).
\end{aligned}
\]

Continuing to substitute, after three expansions we have:

\[
T(n)=a^3T(n/b^3)+a^2f(n/b^2)+af(n/b)+f(n).
\]

Each expansion takes the recursive call down one smaller level. After \(k\) times, the general formula is:

\[
\boxed{
T(n)=a^kT(n/b^k)+
\sum_{i=0}^{k-1}a^i f(n/b^i)
}
\]

The formula has two parts:

- \(a^kT(n/b^k)\): the cost of the remaining subproblems after \(k\) levels of expansion.
- The sum \(\sum_{i=0}^{k-1}a^i f(n/b^i)\): all the direct work performed at levels from \(0\) to \(k-1\).

We may only stop expanding when the subproblem size has reached the base condition. Hence, the next step is to find \(k\).

## 3. Determining the number of levels using the stopping condition

In the division-by-\(b\) model, the size of a subproblem after \(k\) reductions is:

\[
n_k=\frac{n}{b^k}.
\]

We stop when:

\[
\frac{n}{b^k}\le n_0.
\]

Transforming the inequality:

\[
b^k\ge\frac{n}{n_0}
\]

and since \(b>1\):

\[
k\ge\log_b\left(\frac{n}{n_0}\right).
\]

The smallest integer number of expansions satisfying the condition is:

\[
\boxed{
L=\left\lceil\log_b\left(\frac{n}{n_0}\right)\right\rceil
}
\]

Here, \(L\) is the number of steps from the root level down to the base-case level, or the number of edges on a root-to-leaf path in a balanced recursion tree. If we number levels starting from \(0\), the root level is level \(0\), and the leaf level is level \(L\). Thus, the tree has \(L+1\) levels if both the root level and the leaf level are counted.

When \(n_0\) is a constant, we often write concisely:

\[
L=\Theta(\log_b n)=\Theta(\log n).
\]

The base of the logarithm only changes a constant factor, so it does not change the asymptotic growth class.

### Example: halving the input

Suppose at each recursive call, the size decreases from \(n\) down to \(n/2\), and the base case has size \(1\). Choose \(n=1024=2^{10}\). We have:

\[
\frac{1024}{2^k}\le 1
\iff 2^k\ge 1024
\iff k\ge 10.
\]

Thus \(L=10\) reductions are needed. The sizes in order are:

\[
1024,\ 512,\ 256,\ 128,\ 64,\ 32,\ 16,\ 8,\ 4,\ 2,\ 1.
\]

There are 10 transitions from one level to the next and 11 levels if both the first level of size \(1024\) and the last level of size \(1\) are counted.

For integer sizes that are not exact powers of \(b\), algorithms typically use floor division or ceiling division. Then the exact number of levels depends on the rounding rule and the base condition. However, these rules usually only change the number of levels by a small amount; the order of growth remains \(\Theta(\log n)\). If you need the exact number of levels for a specific input, trace the algorithm's exact size-update rule rather than mechanically applying the formula for the continuous model.

## 4. Work at each level

Determining the number of levels is still not enough to conclude the running time. We need to calculate the work of all calls at each level.

With the recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

at level \(i\), starting from level \(0\):

- There are \(a^i\) subproblems.
- Each subproblem has size \(n/b^i\).
- Each call performs direct work \(f(n/b^i)\).
- The total direct work of the entire level is \(a^i f(n/b^i)\).

The following table summarizes that structure:

| Level \(i\) | Number of subproblems | Size of each subproblem | Direct work of the level |
|---:|---:|---:|---:|
| \(0\) | \(1\) | \(n\) | \(f(n)\) |
| \(1\) | \(a\) | \(n/b\) | \(a f(n/b)\) |
| \(2\) | \(a^2\) | \(n/b^2\) | \(a^2 f(n/b^2)\) |
| \(i\) | \(a^i\) | \(n/b^i\) | \(a^i f(n/b^i)\) |
| \(L\) | \(a^L\) | \(n/b^L\le n_0\) | Base-case cost |

Therefore, the total time has the form:

\[
T(n)=
\sum_{i=0}^{L-1}a^i f(n/b^i)
+
a^L T(n/b^L).
\]

The last term sums the cost of all calls at the base level. If each base case has cost \(\Theta(1)\), the cost of the leaf level is \(\Theta(a^L)\). With \(n_0\) fixed and \(L=\lceil\log_b(n/n_0)\rceil\), we have:

\[
a^L=\Theta\left(n^{\log_b a}\right).
\]

This is why the number of calls at the final level can grow significantly even though the recursion depth only grows logarithmically.

**Three quantities must be distinguished:**

- **Recursion depth** measures the number of reductions along the longest path from the root call to a base case.
- **Number of calls at a level** measures how many subproblems exist at that level.
- **Total time** sums the direct work of all calls at all levels, including the base cases.

A recursion tree can have depth only \(\Theta(\log n)\) yet contain \(\Theta(n)\) calls. Small depth does not automatically mean small total time.

## 5. Complete expansion examples

### Example 1: \(T(n)=2T(n/2)+n\)

Suppose \(n=2^m\), \(T(1)=\Theta(1)\). Each call creates two subproblems, each of half the size. The number of expansion levels is:

\[
L=\log_2 n.
\]

Repeated expansion:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&=2\left(2T(n/4)+n/2\right)+n\\
&=4T(n/4)+2n\\
&=8T(n/8)+3n\\
&=\cdots\\
&=2^kT(n/2^k)+kn.
\end{aligned}
\]

Set \(k=L=\log_2 n\). Then \(n/2^L=1\) and \(2^L=n\):

\[
T(n)=nT(1)+n\log_2 n.
\]

Since \(T(1)=\Theta(1)\):

\[
\boxed{T(n)=\Theta(n\log n)}
\]

The result can be checked using the per-level cost. At level \(i\), there are \(2^i\) calls, each directly processing an amount of work proportional to \(n/2^i\). The total cost of that level is:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Each level costs \(\Theta(n)\), and there are \(\Theta(\log n)\) levels with direct work. Therefore, the total cost is \(\Theta(n\log n)\). The cost of the leaves is \(\Theta(n)\), which does not change the result.

### Example 2: \(T(n)=T(n/2)+1\)

Suppose \(n=2^m\) and \(T(1)=\Theta(1)\). Each call creates only one subproblem, so at each level there is only one call. After \(L=\log_2 n\) reductions:

\[
\begin{aligned}
T(n)
&=T(n/2)+1\\
&=T(n/4)+2\\
&=T(n/8)+3\\
&=\cdots\\
&=T(n/2^k)+k.
\end{aligned}
\]

Let \(k=\log_2 n\):

\[
T(n)=T(1)+\log_2 n.
\]

Hence:

\[
\boxed{T(n)=\Theta(\log n)}
\]

This example has the same depth as Example 1, but the total time is smaller because each level has only one call and each call performs constant work.

### Example 3: \(T(n)=3T(n/2)+n\)

Suppose \(n=2^m\) and the base-case cost is constant. At level \(i\), there are \(3^i\) subproblems, each of size \(n/2^i\). The direct work of the level is:

\[
3^i\cdot\frac{n}{2^i}
=n\left(\frac{3}{2}\right)^i.
\]

The cost per level grows exponentially. The last level has \(L=\log_2 n\) and number of calls:

\[
3^L=3^{\log_2 n}=n^{\log_2 3}.
\]

The sum of level costs is an increasing geometric progression, so it has the same order as the last term:

\[
T(n)=\Theta\left(n\left(\frac{3}{2}\right)^L\right)
=\boxed{\Theta\left(n^{\log_2 3}\right)}.
\]

This example shows that the number of levels is still \(\Theta(\log n)\), but the work per level increases because the number of subproblems grows faster than the size of each subproblem shrinks.

### Example 4: \(T(n)=T(n-1)+n\)

Not every recurrence divides the size by a constant. Here, each recursive call reduces the size by one unit. With the base case \(T(1)=\Theta(1)\):

\[
\begin{aligned}
T(n)
&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=\cdots\\
&=T(1)+2+3+\cdots+n.
\end{aligned}
\]

There are \(n-1\) expansions. The sum of integers from \(2\) to \(n\) is:

\[
\frac{n(n+1)}{2}-1.
\]

Therefore:

\[
\boxed{T(n)=\Theta(n^2)}
\]

In this recurrence, the recursion depth is \(\Theta(n)\), unlike the halving recurrence which has depth \(\Theta(\log n)\).

## 6. Other reduction patterns and how to find the number of levels

The way to determine the number of levels always starts by writing the size after \(k\) calls and then solving the stopping inequality.

### Reduction by a fixed amount

Consider:

\[
T(n)=T(n-d)+g(n),
\]

where \(d>0\) is a constant. After \(k\) reductions, the remaining size is \(n-kd\). The stopping condition is:

\[
n-kd\le n_0.
\]

It follows that the smallest number of expansions is:

\[
L=\left\lceil\frac{n-n_0}{d}\right\rceil.
\]

Since \(d\) and \(n_0\) are constants, \(L=\Theta(n)\). When computing time, one must sum \(g(n)\), \(g(n-d)\), \(g(n-2d)\), and the subsequent terms; one must not take just the number of levels as the final result.

### Reduction by a general ratio

If the size at each level is multiplied by a factor \(q\), with \(0<q<1\), then:

\[
n_k=nq^k.
\]

The stopping condition \(nq^k\le n_0\) leads to:

\[
L=
\left\lceil
\frac{\ln(n/n_0)}{\ln(1/q)}
\right\rceil.
\]

Since \(q\) is fixed, the number of levels is still \(\Theta(\log n)\). The division-by-\(b\) case is simply \(q=1/b\).

### Reduction by square root

Consider a recurrence with subproblem size \(\sqrt n\), for example:

\[
T(n)=T(\sqrt n)+1.
\]

After one call, the size is \(n^{1/2}\); after two calls it is \(n^{1/4}\); after \(k\) calls it is:

\[
n_k=n^{1/2^k}.
\]

Suppose we stop when \(n_k\le 2\). We solve:

\[
n^{1/2^k}\le 2
\iff
\frac{\log_2 n}{2^k}\le 1
\iff
2^k\ge\log_2 n.
\]

Therefore:

\[
L=\left\lceil\log_2\log_2 n\right\rceil
\]

and the number of levels is \(\Theta(\log\log n)\). This case shows that not every recursive algorithm has linear or logarithmic depth.

### Multiple branches of unequal sizes

A recurrence such as:

\[
T(n)=T(n/3)+T(2n/3)+f(n)
\]

produces subproblems of different sizes. The branches do not necessarily reach the base case at the same level. In that case, one must look at the deepest path to determine the maximum recursion depth. If the largest size after each step does not exceed \(2n/3\), the maximum depth is of order \(O(\log n)\).

To compute the total time, one cannot assume all nodes at the same level have the same size. One must sum the costs of the nodes that actually appear, or use an appropriate bound for the total cost of the level. The formula \(a^i f(n/b^i)\) in the previous section applies directly to trees with the same branching factor and the same reduction factor at every level.

## 7. Procedure for solving a recurrence by repeated expansion

When encountering a recurrence relation, one can follow this sequence:

1. **Identify the base case.** State clearly below or at which threshold size the algorithm stops, and what the cost is there.
2. **Write the first few expansions.** Replace the recursive call with its recurrence. Keep the coefficients to recognize the pattern.
3. **Generalize after \(k\) steps.** Write the subproblem size, the number of calls, and the total direct cost incurred so far.
4. **Solve the stopping condition.** Find the smallest integer value of \(k\) so that all branches under consideration reach the base case.
5. **Substitute the number of levels into the expression.** Compute the cost across the levels and the base-case cost.
6. **Simplify the sum.** Use arithmetic progression sums, geometric progression sums, or a suitable asymptotic bound.
7. **Check the meaning.** Cross-check the depth, number of calls, and total work against the structure of the algorithm.

A valid expansion must satisfy both conditions: when substituting \(k=1\), the general formula must return to the original recurrence; when choosing \(k=L\), the subproblem size must satisfy the base condition.

## 8. Common mistakes

- **Confusing the number of expansions with the number of levels.** If the root is numbered \(0\) and the leaves are numbered \(L\), there are \(L\) level transitions but \(L+1\) levels when counting both the root and the leaves.
- **Counting only one branch.** With \(a\) branches at each call, level \(i\) has \(a^i\) subproblems in the balanced tree model.
- **Summing the cost of one call instead of the entire level.** You must multiply the direct cost of one node by the number of nodes at that level.
- **Ignoring the base case.** After expanding, the remaining term contains all calls at the leaf level. Their cost must be included.
- **Stopping when the size is "almost small".** The stopping condition must come from the actual base-case threshold of the recurrence.
- **Applying the logarithmic formula to every reduction pattern.** Subtracting a fixed amount usually produces linear depth; taking square roots can produce \(\Theta(\log\log n)\) depth.
- **Treating the number of levels as the running time.** The number of levels only indicates depth. To get the running time, you must sum the work of all calls.
- **Ignoring rounding rules.** For integer sizes, floor division and ceiling division can change the exact number of levels. State clearly which model is being used.

## 9. Recursion depth and stack memory

In a sequential recursive algorithm, each call typically needs a stack frame containing parameters, local variables, and information to resume after the child call finishes. If each frame uses \(\Theta(1)\) memory and calls are processed in the usual recursive manner, stack memory is usually proportional to the maximum depth.

For example, with \(T(n)=2T(n/2)+n\), the recursion tree has \(\Theta(\log n)\) levels. The total number of nodes can be \(\Theta(n)\), but a root-to-leaf path has only \(\Theta(\log n)\) nodes. Therefore, the stack of a sequential execution usually needs \(\Theta(\log n)\) frames, if each frame has constant size. The total memory of the entire algorithm may also include auxiliary arrays, data regions, and memory allocated by the calls.

For algorithms with multiple branches, one should not take the total number of calls as the stack depth. Branches may be processed sequentially; in that case, the depth depends on the active path. If branches run in parallel, memory requirements and scheduling may differ, so they must be analyzed under the specific execution model.

## 10. Self-check exercises

### Exercise 1

Given:

\[
T(n)=T(n/3)+2,\qquad T(1)=\Theta(1),
\]

with \(n=3^m\). Determine the number of expansions and the growth order of \(T(n)\).

**Solution.** After \(k\) times, the remaining size is \(n/3^k\). Stopping when \(n/3^k=1\), so \(k=\log_3 n\). Each level has one call and constant direct cost:

\[
T(n)=T(1)+2\log_3 n=\Theta(\log n).
\]

### Exercise 2

Given:

\[
T(n)=4T(n/2)+n^2,\qquad T(1)=\Theta(1),
\]

with \(n=2^m\). What is the direct cost at each level?

**Solution.** Level \(i\) has \(4^i\) subproblems, each of size \(n/2^i\). Since the direct cost of one subproblem is the square of its size, the total cost of level \(i\) is:

\[
4^i\left(\frac{n}{2^i}\right)^2=n^2.
\]

There are \(\log_2 n\) expansion levels before reaching the leaves. The level costs are \(\Theta(n^2\log n)\); the leaf cost is \(\Theta(4^{\log_2 n})=\Theta(n^2)\). Therefore:

\[
T(n)=\Theta(n^2\log n).
\]

### Exercise 3

Given:

\[
T(n)=T(n-3)+n,\qquad T(n)=\Theta(1)\text{ when }n\le 1.
\]

What order is the recursion depth?

**Solution.** Each call reduces the size by three units. The number of steps needed is approximately \(n/3\), so the depth is \(\Theta(n)\). The total time is the sum of terms spaced three units apart, from order \(n\) down to constant order; this is an arithmetic progression with \(\Theta(n)\) terms and each term at most \(O(n)\). Hence, \(T(n)=\Theta(n^2)\).

### Exercise 4

A recurrence has \(a\) subproblems at each call, each of size \(n/b\). If the depth is \(\Theta(\log n)\), can we conclude that the total time is \(\Theta(\log n)\)?

**Solution.** No. The depth only gives the number of levels. The total time also depends on the number of subproblems at each level and the direct cost of each subproblem. For instance, \(T(n)=2T(n/2)+n\) has depth \(\Theta(\log n)\), but each level costs \(\Theta(n)\), so the total time is \(\Theta(n\log n)\).

## 11. Conclusion on the method

Repeated expansion turns a recurrence relation into an expression that clearly shows the remaining subproblems and the work already incurred. The decisive points are determining the exact size after \(k\) reductions, solving the stopping condition to find the number of levels, and then summing the costs of all calls at each level and the base cases.

When analyzing an algorithm, always record the recursion depth, the number of calls at each level, and the level cost separately. Writing them this way helps avoid confusing the height of the recursion tree with the total amount of work the algorithm performs.
