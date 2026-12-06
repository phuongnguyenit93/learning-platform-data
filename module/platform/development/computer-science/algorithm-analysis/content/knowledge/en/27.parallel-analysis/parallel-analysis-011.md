# Work-span analysis for reductions, prefix sums, and divide-and-conquer

*Chapter: Parallel Analysis*

A parallel algorithm must be evaluated by both its total amount of work and the length of its dependency chain. Two algorithms can perform the same number of operations yet have vastly different parallel running times: an algorithm grouping computations into a balanced tree can have logarithmic depth, whereas a sequential computation chain has linear depth.

The **work-depth model** describes this using:

- \(W(n)\): total work, i.e., the total number of operations or total duration of all tasks.
- \(D(n)\): depth/span, i.e., the time of the longest dependency path in the task model.
- \(P\): number of available processors.
- \(T_P(n)\): running time on \(P\) processors.

With unit tasks, identical processors, and an appropriate schedule, we have the lower bound:

\[
T_P(n)\ge\max\left\{\frac{W(n)}P,D(n)\right\},
\]

and the greedy scheduling upper bound from Brent's theorem:

\[
T_P(n)=O\left(\frac{W(n)}P+D(n)\right).
\]

Sequential summation, prefix scan, and divide-and-conquer algorithms are three examples showing how DAG construction directly affects \(W\), \(D\), and exploitable parallelism. The goal is usually to keep work close to the best sequential algorithm while making depth small.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and space of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input size. Work-depth is a tool for analyzing parallel efficiency alongside memory, communication, and resource constraints.

## 1. DAGs and the two work-depth measures

A parallel computation can be represented by a directed acyclic graph (DAG):

\[
G=(V,E).
\]

Each vertex is a task; edge \(u\to v\) means task \(v\) must wait for \(u\) to finish. Tasks without dependency relations can execute concurrently.

For unit tasks:

\[
W=|V|.
\]

Depth is the number of tasks along a path with the most vertices:

\[
D=\max_{\pi\text{ is a path in the DAG}}|\pi|.
\]

If tasks have durations \(w(v)\), we use:

\[
W=\sum_{v\in V}w(v),
\qquad
D=\max_{\pi}\sum_{v\in\pi}w(v).
\]

Work measures total processing resources. Depth measures the portion of work that must traverse sequentially. An algorithm with small work can still have large depth; an algorithm with small depth yet excessive work can also waste resources.

## 2. From work and depth to time on P processors

In \(T_P\) units of time, \(P\) processors can execute at most \(P T_P\) units of work. Since \(W\) work must be completed:

\[
W\le P T_P
\quad\Rightarrow\quad
T_P\ge W/P.
\]

Every dependency path of length \(D\) must run in order, so:

\[
T_P\ge D.
\]

Combining:

\[
\boxed{T_P\ge\max\{W/P,D\}.}
\]

With an appropriate greedy schedule in the work-depth model, Brent's theorem gives the upper bound:

\[
T_P=O(W/P+D).
\]

Since sum \(a+b\) and \(\max(a,b)\) differ by at most a factor of 2, this upper bound and lower bound match in asymptotic order. This is why the two quantities \(W,D\) are strong enough to predict the time of a good parallel schedule in the idealized model.

## 3. Sequential summation and tree-reduction summation

Given \(n\) numbers \(x_1,\ldots,x_n\), compute:

\[
S=x_1+x_2+\cdots+x_n.
\]

### Sequential summation

We can compute:

~~~text
sum_sequential(x):
    s = 0
    for i = 1 to n:
        s = s + x[i]
    return s
~~~

There are \(n\) additions, and each subsequent addition must wait for the previous result:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(n).
\]

### Parallel reduction tree

If the operation is associative, we can change parenthesization while keeping element order. When \(n\) is a power of 2, add pairs at the first level, add pair sums at the next level, and continue to one result.

Example with eight elements:

\[
\begin{aligned}
&s_1=x_1+x_2,\quad s_2=x_3+x_4,\\
&s_3=x_5+x_6,\quad s_4=x_7+x_8,\\
&t_1=s_1+s_2,\quad t_2=s_3+s_4,\\
&S=t_1+t_2.
\end{aligned}
\]

Each level can run in parallel. The tree has \(n-1\) addition nodes and \(\log_2 n\) levels:

\[
\boxed{W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).}
\]

Work stays linear like the sequential method, while depth drops from linear to logarithmic. This is a **work-efficient** algorithm.

## 4. Associativity condition and operation order

A reduction tree preserves the result only when the operation is associative:

\[
(a\otimes b)\otimes c=a\otimes(b\otimes c).
\]

If the operation is non-commutative, we can still use a balanced tree provided we preserve the left-to-right order of elements. Associativity allows changing parenthesization; it does not allow arbitrarily swapping element order.

Examples:

- Non-overflowing integer addition is associative.
- Matrix multiplication is associative yet non-commutative; the tree must preserve multiplication order.
- String concatenation is associative in content, though string-copying cost must be analyzed separately.

Floating-point numbers have rounding errors. In machine arithmetic, \((a+b)+c\) may differ from \(a+(b+c)\) due to rounding, even though exact real addition is associative. Thus, parallel reduction on floats can yield a result different from sequential addition; applications must tolerate the error or use a method ensuring reproducibility.

## 5. Lower bounds for reduction

With binary reduction, each operation combines at most two values. Combining \(n\) values into one result requires at least \(n-1\) combining operations:

\[
W(n)=\Omega(n).
\]

Since a binary tree has fan-in 2, a path of depth \(D\) can depend on at most \(2^D\) leaves. To combine \(n\) inputs:

\[
2^D\ge n
\quad\Rightarrow\quad
D\ge\lceil\log_2 n\rceil.
\]

A balanced tree meets both bounds:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).
\]

This depth bound relies on the assumption that each node has fan-in bounded by 2. If hardware provides a reduction operation with larger fan-in, the model must be changed and that operation's cost accounted for.

## 6. Blockwise summation on P processors

A practical implementation splits the array into \(P\) nearly equal segments:

1. Each processor sequentially sums its own segment.
2. Local sums are fed into a reduction tree.

Each segment has roughly \(n/P\) elements. Work remains:

\[
W(n)=\Theta(n).
\]

The longest path consists of local summation plus the combining tree:

\[
D_P(n)=O(n/P+\log P).
\]

Therefore, time on \(P\) processors can achieve:

\[
T_P(n)=O(n/P+\log P)
\]

in the idealized model. This reduces overhead compared to creating a separate task for each pair of elements when \(n\) is very large and \(P\) is finite.

If segments differ in size, the processor receiving the longest segment can determine local-phase time. Split evenly or use dynamic scheduling when per-element costs differ.

## 7. What is a prefix scan?

Given sequence \(x_1,\ldots,x_n\) and an associative operation \(\otimes\), prefix scan produces all prefix results:

\[
y_i=x_1\otimes x_2\otimes\cdots\otimes x_i.
\]

For addition:

\[
y_i=\sum_{j=1}^{i}x_j.
\]

Example input:

\[
[3,1,4,2]
\]

has inclusive prefix sum:

\[
[3,4,8,10].
\]

Scan differs from reduction:

- Reduction returns only one final value.
- Scan returns \(n\) prefix values.

Scan is foundational for parallel compact/filter, write-position allocation, histogram construction, radix sort, offset computation, and many other parallel algorithms.

## 8. Inclusive scan and exclusive scan

For an operation with identity element \(e\), we distinguish:

**Inclusive scan:**

\[
y_i=x_1\otimes\cdots\otimes x_i.
\]

**Exclusive scan:**

\[
z_1=e,\qquad
z_i=x_1\otimes\cdots\otimes x_{i-1}\quad(i>1).
\]

For addition, the identity element is 0. Example:

| Input | Inclusive scan | Exclusive scan |
|---|---|---|
| \([3,1,4,2]\) | \([3,4,8,10]\) | \([0,3,4,8]\) |

Exclusive scan is very useful when determining the write position of each selected element. If the \(i\)-th element is kept, the prefix value before it tells how many elements have been written before that position.

## 9. Why is scan harder than reduction?

Reduction only needs one path folding results into a single root node. Scan must produce all \(n\) prefixes, and each prefix has dependency relations with the elements preceding it.

A sequential way to compute it:

~~~text
prefix_sequential(x):
    s = identity
    for i = 1 to n:
        s = s op x[i]
        output[i] = s
    return output
~~~

The algorithm has:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(n).
\]

We want to keep work linear while reducing depth to logarithmic. Parallel scan trees achieve this goal through two phases: upsweep to build segment sums and downsweep to distribute prefixes to each segment.

## 10. Blelloch scan: the two-phase idea

Blelloch scan uses a balanced binary tree.

**Upsweep (reduce) phase:**

- Pair adjacent elements into segment sums.
- At the next level, pair segment sums.
- Continue until the root holds the sum of the entire sequence.

**Downsweep phase:**

- Set the prefix before the entire sequence to the identity element \(e\) at the root.
- Pass the left segment's prefix down the tree.
- The right segment's prefix equals the prefix before the node combined with the left segment sum.
- Continue down to the leaves; each leaf receives the prefix preceding its corresponding element.

Both phases have \(\Theta(\log n)\) levels. Each level performs \(O(n)\) total work across active nodes; total tree nodes are \(O(n)\).

Therefore:

\[
\boxed{W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).}
\]

For inclusive scan, once exclusive prefixes \(z_i\) are available, compute:

\[
y_i=z_i\otimes x_i.
\]

This conversion takes \(O(n)\) work and \(O(1)\) additional depth if the final combinations run in parallel.

## 11. Illustrating upsweep and downsweep

With input:

\[
[a,b,c,d]
\]

and associative operation \(\otimes\), upsweep produces:

\[
u=a\otimes b,\qquad v=c\otimes d,
\]

then:

\[
r=u\otimes v.
\]

In downsweep, the root receives prefix \(e\). The left branch receives \(e\), the right branch receives:

\[
e\otimes u=u.
\]

Continuing to the leaves:

- Leaf \(a\) receives \(e\).
- Leaf \(b\) receives \(e\otimes a=a\).
- Leaf \(c\) receives \(u=a\otimes b\).
- Leaf \(d\) receives \(u\otimes c\).

This is the exclusive scan:

\[
[e,\ a,\ a\otimes b,\ a\otimes b\otimes c].
\]

Inclusive scan is produced by combining each prefix with its corresponding element. If \(\otimes\) is non-commutative, the combination order must always be left prefix first, current segment second.

## 12. Arrays whose length is not a power of 2

Simple balanced trees are easiest to describe when \(n=2^k\). If \(n\) is not a power of 2, one can:

1. Pad to the next power of 2 using the identity element \(e\); or
2. Use an incomplete binary tree and pair segments of similar sizes.

Let \(q=2^{\lceil\log_2n\rceil}\). We have:

\[
n\le q<2n.
\]

Therefore, padding increases tree size by at most a factor less than 2. For an operation with an identity:

\[
W(n)=O(q)=O(n),\qquad D(n)=O(\log q)=O(\log n).
\]

Padding leaves do not alter prefixes of real data because \(e\) is the identity element:

\[
x\otimes e=e\otimes x=x.
\]

If the operation is only associative without an identity element, missing leaves must be handled via an incomplete tree or a dedicated rule; one cannot arbitrarily pad with 0 for every operation.

## 13. Hillis–Steele scan and the work-depth trade-off

Another scan method is Hillis–Steele. In round \(j\), every position \(i\) far enough along combines its current value with the value \(2^j\) positions earlier.

The number of rounds is:

\[
\lceil\log_2 n\rceil.
\]

Each round can update \(O(n)\) positions in parallel. Hence:

\[
W(n)=\Theta(n\log n),\qquad
D(n)=\Theta(\log n).
\]

Hillis–Steele has logarithmic depth yet work exceeds linear by a factor of \(\log n\). Blelloch scan reduces work to \(\Theta(n)\) while still maintaining depth \(\Theta(\log n)\).

This is an important example: minimizing depth alone is not enough. An algorithm with low depth yet excessive work may require more resources and be less efficient when processors are finite.

## 14. Lower bounds for prefix scan

For a scan on \(n\) elements, the output has \(n\) prefixes. If every result must be output explicitly, merely writing the output takes:

\[
W(n)=\Omega(n).
\]

In the binary associative operation model, the final prefix is a reduction of all \(n\) inputs. The computation path combining them has depth at least:

\[
D(n)=\Omega(\log n).
\]

Blelloch scan achieves:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n),
\]

so both work and depth are asymptotically optimal in this model.

The depth bound depends on bounded fan-in and unit combining cost. If hardware provides a specialized scan instruction or primitive with different fan-in, state the corresponding model.

## 15. Application: parallel compact/filter

Given array \(x_1,\ldots,x_n\) and a condition keeping element \(i\) if \(p_i=1\) and discarding it otherwise.

We need to find the new position of each kept element. Create flag array:

\[
p_i=
\begin{cases}
1,&\text{if keeping }x_i,\\
0,&\text{if discarding }x_i.
\end{cases}
\]

Exclusive prefix sum:

\[
z_i=\sum_{j=1}^{i-1}p_j
\]

tells how many elements are kept before position \(i\). If \(p_i=1\), element \(x_i\) is written to position \(z_i+1\) in the 1-indexed result array.

Steps:

1. Compute flags \(p_i\) in parallel.
2. Scan to compute destination positions.
3. Write each kept element to its own position.

Work is \(\Theta(n)\) if the predicate has constant cost. Scan has depth \(\Theta(\log n)\); flag computation and writes can run in parallel. Total work stays \(\Theta(n)\), with logarithmic depth in the idealized model.

## 16. Divide-and-conquer: recurrence for work

A divide-and-conquer algorithm typically:

1. Divides the problem into subproblems.
2. Solves the subproblems.
3. Combines the results.

If it creates \(a\) subproblems of size \(n/b\), and the divide/combine step has work \(g(n)\), the work recurrence usually has the form:

\[
W(n)=aW(n/b)+g(n).
\]

This is a recurrence for total work because all subproblems must be solved. Even if subproblems are independent and can run concurrently, total work still adds up.

Example:

\[
W(n)=2W(n/2)+\Theta(n)
\]

has solution:

\[
W(n)=\Theta(n\log n).
\]

This is the total work of an algorithm with two sub-branches and a linear combine step.

## 17. Divide-and-conquer: recurrence for depth

If subproblems are independent and can run concurrently, times of the sub-branches do not add. The slowest branch determines the wait time before combining:

\[
D(n)=\max_i D_i(n/b)+h(n),
\]

where \(h(n)\) is the depth of the divide/combine portion lying on the dependency path.

With \(a\) sub-branches of equal size:

\[
\boxed{D(n)=D(n/b)+h(n).}
\]

This is the core difference from the work recurrence:

- Work sums the costs of all branches.
- Depth follows the longest branch, then adds dependent work after the branches.

If subproblems are not independent or combining depends on results sequentially, the depth recurrence must reflect actual dependency edges rather than mechanically applying the parallel formula.

## 18. Example: parallel mergesort

Mergesort splits the array into two halves, sorts each half, and merges the two sorted halves.

The two recursive calls on the two halves are independent and can run in parallel. Merging can also be implemented in parallel using a work-efficient merge algorithm with:

\[
W_{\mathrm{merge}}(n)=\Theta(n),
\qquad
D_{\mathrm{merge}}(n)=\Theta(\log n).
\]

Then mergesort work is:

\[
W(n)=2W(n/2)+\Theta(n)
=\Theta(n\log n).
\]

Depth:

\[
D(n)=D(n/2)+\Theta(\log n).
\]

Summing across \(\log n\) recursion levels:

\[
D(n)=\Theta(\log^2 n).
\]

Therefore work-efficient parallel mergesort has:

\[
\boxed{
W(n)=\Theta(n\log n),\qquad
D(n)=\Theta(\log^2 n).
}
\]

Parallelism:

\[
\frac{W(n)}{D(n)}
=\Theta\left(\frac{n}{\log n}\right).
\]

The algorithm can exploit many processors, though depth still grows as \(\log^2 n\) due to sequential merge phases across recursion levels.

## 19. If the merge step runs sequentially

Suppose the two halves are sorted in parallel yet the merge step uses a sequential algorithm with:

\[
W_{\mathrm{merge}}(n)=\Theta(n),
\qquad
D_{\mathrm{merge}}(n)=\Theta(n).
\]

Work stays:

\[
W(n)=2W(n/2)+\Theta(n)
=\Theta(n\log n).
\]

Yet depth becomes:

\[
D(n)=D(n/2)+\Theta(n)
=\Theta(n).
\]

Therefore:

\[
\frac WD=\Theta(\log n).
\]

Parallelism drops sharply. Even though the two recursive sort calls run concurrently, a sequential merge at each level creates a long dependency path. This example shows that the combine step can decide the parallelism of the entire algorithm.

## 20. Depth recurrence examples with different combine patterns

Suppose there are two subproblems of size \(n/2\):

| Combine step | Depth recurrence | Typical solution |
|---|---|---|
| \(O(1)\) depth | \(D(n)=D(n/2)+O(1)\) | \(O(\log n)\) |
| \(O(\log n)\) depth | \(D(n)=D(n/2)+O(\log n)\) | \(O(\log^2 n)\) |
| \(O(n)\) sequential | \(D(n)=D(n/2)+O(n)\) | \(O(n)\) |

In all three cases, work can be the same if the combine step has the same operation count. Depth differs because the dependency structure of combining differs.

## 21. Work-efficiency

A parallel algorithm is called work-efficient if its work has the same asymptotic order as the running time of the best sequential algorithm or a suitable reference sequential algorithm:

\[
W_{\mathrm{parallel}}(n)
=\Theta(T_{\mathrm{sequential}}(n)).
\]

Examples:

- Reduction tree has work \(\Theta(n)\), same order as sequential sum.
- Blelloch scan has work \(\Theta(n)\), same order as sequential scan.
- Hillis–Steele scan has work \(\Theta(n\log n)\), larger than linear sequential scan by a factor of \(\log n\), so it is not work-efficient by this standard.
- Parallel mergesort has work \(\Theta(n\log n)\), same order as sequential comparison mergesort.

Work-efficiency helps avoid algorithms that create excessive tasks or operations merely to lower depth. Still, work-efficient does not automatically mean fast on real hardware if locality is poor or communication overhead is high.

## 22. Brent and reading work-depth recurrences

Once \(W(n)\) and \(D(n)\) are obtained, time on \(P\) processors can be estimated as:

\[
T_P(n)=O(W(n)/P+D(n)).
\]

For example, with work-efficient scan:

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n),
\]

so:

\[
T_P(n)=O(n/P+\log n).
\]

With parallel mergesort:

\[
T_P(n)=O(n\log n/P+\log^2 n).
\]

These expressions are bounds in the idealized model. Once processor count exceeds \(W/D\), the depth term dominates and adding \(P\) cannot push time below depth.

## 23. Tasks with heterogeneous costs

In practice, operations do not necessarily take the same duration. For example, a large-integer multiplication may be costlier than addition; one recursive branch may process more data than another.

Then:

- Work is the sum of costs of all tasks.
- Depth is the sum of costs along the most expensive dependency path.
- Work recurrence sums costs of all subproblems.
- Depth recurrence takes the slowest sub-branch if branches run in parallel.

If branch durations differ:

\[
D(n)=\max\{D_1(n),D_2(n),\ldots,D_a(n)\}+h(n).
\]

One cannot replace max with an average branch when proving worst-case bounds. For randomized algorithms or distributed inputs, expectations can be analyzed separately while stating the type of guarantee.

## 24. Task creation overhead and parallelism threshold

Basic work-depth usually treats task creation and scheduling as free. On real systems, each task may incur:

- Task creation and enqueuing cost.
- Synchronization cost when waiting for results.
- Data transfer cost across cores or devices.
- Context-switching and memory contention costs.

If each task does only a few operations, overhead can exceed useful work. A common approach is grouping multiple elements into a block so each task processes a segment.

When analyzing block size, balance:

- Block too small: many tasks, high scheduling overhead.
- Block too large: few tasks, processors may sit idle or suffer load imbalance.
- Moderate block: enough tasks to fill the machine while each task has enough work to offset overhead.

Hence, the \(O(W/P+D)\) bound should be viewed as an ideal baseline; benchmarks must also measure practical overhead.

## 25. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Counting only work while ignoring depth | Misses the dependency chain limiting parallelism | Draw the DAG and find the critical path |
| Adding branch works to compute depth | Independent branches run concurrently | Use max depth across branches |
| Using max instead of total work | Every branch still must execute | Sum work across all branches |
| Assuming reduction has \(O(1)\) depth | Bounded fan-in creates a multi-level tree | Compute tree depth, usually \(\Theta(\log n)\) |
| Calling Hillis–Steele scan linear-work | Each round updates many positions | Compute \(W=\Theta(n\log n)\) |
| Padding with 0 for arbitrary operations | Identity element depends on the operation | Identify the identity or use an incomplete tree |
| Changing operand order for non-commutative operations | Results can change | Preserve left-to-right order in the tree |
| Treating floating-point addition as strictly associative | Floating-point rounding can alter results | State error/reproducibility rules |
| Optimizing only depth | Work may grow too much | Evaluate work-efficiency as well |
| Omitting task and synchronization overhead | Ideal bounds can be far from practice | Measure and include implementation costs |
| Using sequential sub-branch depth recurrence | Ignores concurrency between branches | Use max when branches are independent |

## 26. Work-depth analysis workflow

For a summation, scan, or divide-and-conquer algorithm:

1. **Define the model.** Unit or weighted tasks; is the operation associative?
2. **Draw the DAG.** Represent tasks and dependency edges.
3. **Compute work.** Sum task counts or total weights.
4. **Compute depth.** Find the longest dependency path.
5. **Write the work recurrence.** Sum work of all subproblems and divide/combine steps.
6. **Write the depth recurrence.** Take the slowest branch when branches are independent, then add dependent combine work.
7. **Solve the recurrences.** Use recursion trees or appropriate theorems separately for work and depth.
8. **Check work-efficiency.** Compare against the reference sequential algorithm.
9. **Compute parallelism.** Use \(W/D\) to estimate parallelism potential.
10. **Estimate time on P processors.** Use lower bound \(\max(W/P,D)\) and Brent upper bound \(O(W/P+D)\).
11. **Account for real costs.** Communication, memory, I/O, synchronization, and scheduling.
12. **Verify empirically.** Measure work, estimated span, speedup, efficiency, and overhead.

## 27. Self-check exercises

### Exercise 1

What are the optimal asymptotic orders of work and depth for a binary reduction on \(n\) elements?

**Answer:**

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).
\]

### Exercise 2

Why can a reduction tree preserve output order for an associative yet non-commutative operation?

**Answer:** The tree only changes parenthesization; if left segments are always kept before right segments, operand order does not change.

### Exercise 3

What are the asymptotic orders of work and depth for Blelloch scan?

**Answer:**

\[
W(n)=\Theta(n),\qquad D(n)=\Theta(\log n).
\]

### Exercise 4

Hillis–Steele scan has \(O(\log n)\) rounds and each round updates \(O(n)\) positions. What is its work?

**Answer:**

\[
\Theta(n\log n).
\]

### Exercise 5

For parallel mergesort using a parallel merge with work \(\Theta(n)\) and depth \(\Theta(\log n)\), what are the work and depth of the entire algorithm?

**Answer:**

\[
W(n)=\Theta(n\log n),\qquad D(n)=\Theta(\log^2 n).
\]

### Exercise 6

If the merge step of mergesort runs sequentially with depth \(\Theta(n)\), what is the asymptotic order of depth for the whole algorithm?

**Answer:**

\[
D(n)=D(n/2)+\Theta(n)=\Theta(n).
\]

### Exercise 7

With \(W=10^6\), \(D=100\), \(P=1000\), what are the asymptotic orders of the lower bound and Brent upper bound?

**Answer:** The lower bound is \(\max(1000,100)=1000\). The upper bound is \(O(1000+100)=O(1100)\), matching the lower bound in asymptotic order in the idealized model.

## 28. Conclusion

Work-depth analysis separates total work from the longest dependency chain. With \(P\) processors, every schedule must satisfy:

\[
T_P\ge\max\{W/P,D\},
\]

and an appropriate greedy schedule has upper bound \(O(W/P+D)\) in the idealized model. Reduction trees and Blelloch scan achieve linear work with logarithmic depth; Hillis–Steele scan has logarithmic depth yet increases work to \(\Theta(n\log n)\). In divide-and-conquer, work sums costs across all branches, while depth follows the slowest branch when branches are independent and then adds dependent combining work. Parallel mergesort illustrates how the depth of the merge step determines the parallelism of the entire algorithm.

A good analysis must state assumptions about associativity, fan-in, task durations, operand ordering, and communication costs. Work-efficiency is a key condition so parallel algorithms do not expend excessive operations; low depth enables utilizing many processors. Finally, scheduling, synchronization, memory, and I/O overhead must be considered when moving from theoretical models to practical implementations.
