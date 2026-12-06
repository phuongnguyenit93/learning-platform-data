# Iterated logarithm and inverse Ackermann function at a conceptual level

In algorithm analysis, we commonly encounter growth rates such as constant, logarithmic, linear, and \(n\log n\). However, some algorithms have costs that grow even slower than a logarithm: the iterated logarithm \(\log^* n\) and the inverse Ackermann function \(\alpha(n)\). These two functions appear in advanced analyses, especially when the number of data transformations or the amortized cost depends on a very deep hierarchical structure. They grow so slowly that they typically take only small values at practical data scales, yet mathematically they still grow without bound as the input approaches infinity.

This lesson belongs to the **Growth Rates** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also combines lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement. The goal of this lesson is to recognize these two very slow growth rates, understand how they are defined, know why they appear in analysis, and properly interpret results containing \(\log^* n\) or \(\alpha(n)\).

## 1. Why are very slow-growing functions needed?

Many algorithms can be analyzed using a few familiar classes:

\[
1,\quad \log n,\quad n,\quad n\log n,\quad n^2.
\]

However, not every algorithm has costs belonging to these classes. Some algorithms repeat a transformation that reduces size faster than halving; the number of steps may be only the number of consecutive logarithms taken until the value is small enough. Some data structures have amortized costs proven using a hierarchy of extremely fast-growing functions; when inverting that hierarchy, we obtain the inverse Ackermann function, which grows even slower than the iterated logarithm.

These two functions are useful because they describe the tiny extra cost component in certain algorithms:

- \(\log^* n\) counts the number of consecutive logarithms needed to bring \(n\) down to a fixed threshold.
- \(\alpha(n)\) is a form of inverse of an Ackermann hierarchy; it counts the hierarchy level needed to surpass the size \(n\).

When an algorithm runs in \(O(n\alpha(n))\) time, one should not replace \(\alpha(n)\) with 0 or treat it as a constant in the mathematical sense. One can say that this function is very small at practical sizes, yet it must still be kept in the asymptotic expression if analyzing for all \(n\).

## 2. Definition of the iterated logarithm \(\log^* n\)

The iterated logarithm, denoted \(\log^* n\) (read as "log-star of \(n\)"), is the number of times the base-2 logarithm must be taken consecutively for the result to be no greater than 1.

To define it clearly, set:

\[
\log^{(0)} n=n,
\qquad
\log^{(k+1)}n=\log_2\left(\log^{(k)}n\right)
\]

while the current value is still greater than 1. For \(n>1\):

\[
\boxed{\log^* n
=\min\{k\geq0:\log^{(k)}n\leq1\}.}
\]

By this convention, \(\log^* n=0\) when \(0<n\leq1\). In algorithm analysis, the input is usually a positive integer and we are mainly concerned with \(n>1\).

Important point: \(\log^* n\) counts the number of times the logarithm is taken, not the value of a single logarithm, nor \(\log(\log n)\) with exactly two applications of the logarithm.

### 2.1. Step-by-step calculation examples

For \(n=16\):

\[
16
\xrightarrow{\log_2}4
\xrightarrow{\log_2}2
\xrightarrow{\log_2}1.
\]

3 applications of the logarithm are needed, therefore:

\[
\log^*16=3.
\]

For \(n=65536=2^{16}\):

\[
65536
\to16
\to4
\to2
\to1,
\]

so:

\[
\log^*65536=4.
\]

For \(n=2^{65536}\), the first logarithm brings the value to 65536; then 4 more applications are needed as in the example above. Hence \(\log^*(2^{65536})=5\).

### 2.2. Thresholds growing as power towers

We can understand the iterated logarithm through a sequence of thresholds:

\[
L_0=1,\qquad L_{k+1}=2^{L_k}.
\]

The first few values:

| \(k\) | \(L_k\) |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 16 |
| 4 | 65,536 |
| 5 | \(2^{65,536}\) |

By definition:

\[
\log^*n=\min\{k:n\leq L_k\}.
\]

In other words, \(\log^*n\) is the smallest height of a base-2 power tower in the threshold sequence above that is large enough to cover \(n\). The thresholds grow extremely fast, so the number of logarithm applications grows very slowly.

### 2.3. Base of the logarithm

In the definition, we chose base 2 to make the calculation concrete. Other references may choose a different fixed base greater than 1 or a different stopping threshold. These conventions can change the function value by a small constant amount, but do not alter the extremely slow growth nature of the iterated logarithm. When exact values must be calculated, the exact convention specified by the problem or reference must be used.

## 3. Comparing \(\log^* n\) with ordinary logarithms

An ordinary logarithm returns a numerical value:

\[
\log_2 n.
\]

The iterated logarithm returns the number of times the logarithm is taken:

\[
\log^*n.
\]

For instance, for \(n=65536\), we have \(\log_2n=16\), yet \(\log^*n=4\). The two expressions measure two different quantities.

For sufficiently large \(n\), the iterated logarithm grows slower than an ordinary logarithm:

\[
\log^*n=o(\log n).
\]

This can be visualized from the definition: for \(\log^*n\) to increase by one unit, \(n\) must surpass a threshold formed by raising 2 to the power of the previous threshold. Meanwhile, \(\log n\) only needs to increase according to the value of the ordinary logarithm.

A conceptual comparison:

\[
1 \prec \log^*n \prec \log n \prec n,
\]

where \(\prec\) denotes that the function on the left grows slower than the function on the right as \(n\) approaches infinity. This symbol describes growth rates, not the running-time order of every program with different constant factors on finite inputs.

### 3.1. A loop with \(\log^* n\) iterations

Consider the pseudocode:

~~~text
x = n
dem = 0
while x > 1:
    x = log2(x)
    dem = dem + 1
return dem
~~~

Each iteration replaces \(x\) with \(\log_2x\). By definition, the number of iterations is \(\log^*n\). If each iteration performs a constant number of operations and computing the logarithm is treated as a constant-time operation in the model being used, the running time is:

\[
T(n)=\Theta(\log^*n).
\]

In an arbitrary-precision arithmetic model, computing the logarithm itself might not be \(O(1)\). In that case, the cost of the logarithm operation must be accounted for separately. The example above is meant to illustrate the iteration count, not to claim that every number representation has a constant-time logarithm operation.

### 3.2. Distinguishing from a halving loop

The loop:

~~~text
x = n
while x > 1:
    x = x / 2
~~~

has roughly \(\log_2n\) iterations, not \(\log^*n\). Each halving step reduces the value by a fixed ratio; the iterated logarithm repeatedly takes the logarithm of the current value. The two transformations have very different reduction speeds.

## 4. When does \(\log^* n\) appear?

The iterated logarithm can appear when:

- An algorithm repeatedly applies the logarithm to the size or an intermediate quantity.
- A data structure partitions levels according to power-tower thresholds.
- A proof analyzes the number of tiers of a process where thresholds between tiers grow exponentially.
- An algorithm has a number of iterations depending on the number of repeated transformations bringing a quantity down to a fixed threshold.

One should not attach \(\log^*n\) to every divide-and-conquer algorithm. Standard halving produces \(\Theta(\log n)\) levels; only when the iteration or hierarchy has the corresponding structure does \(\log^*n\) appear.

Some advanced data-structure analyses use \(\log^*n\) to describe the number of tiers or how many times a quantity can move across levels. In those cases, the proof usually depends on how thresholds and structural invariants are defined; looking only at source code containing division or logarithms is not enough to conclude this.

## 5. Ackermann hierarchy: intuitive idea

The Ackermann function is a famous integer function that grows very fast. The key point for algorithm analysis is not computing one of its gigantic values, but understanding that it creates a growth hierarchy far exceeding familiar elementary functions.

We can picture the levels:

- Low levels produce nearly linear functions.
- The next level produces functions growing as fast as exponentials.
- Higher levels iterate the growth of the previous level many times.
- As the level index increases, the function value surpasses power towers of increasing height.

The inverse Ackermann function reverses this hierarchy. Because the Ackermann function grows extremely fast, its inverse grows extremely slowly.

## 6. An Ackermann definition for orientation

There are many ways to define and index the Ackermann function. To have a consistent example, we use the following two-parameter version with \(i,j\) being non-negative integers:

\[
A(0,j)=j+1,
\]

\[
A(i+1,0)=A(i,1),
\]

\[
A(i+1,j+1)=A(i,A(i+1,j)).
\]

At each level \(i+1\), the function is constructed by iterating the function at level \(i\). As the level increases, the growth rate increases very rapidly.

The first few levels have the form:

| Level \(i\) | Function form \(A(i,j)\) |
|---:|---|
| 0 | \(j+1\) |
| 1 | \(j+2\) |
| 2 | \(2j+3\) |
| 3 | \(2^{j+3}-3\) |
| 4 | Grows as an iterated power tower |

We can verify level 2:

\[
A(2,0)=A(1,1)=3,
\]

and:

\[
A(2,j+1)=A(1,A(2,j))=A(2,j)+2,
\]

so \(A(2,j)=2j+3\). At level 3, each step applies the level-2 function to the previous result, leading to:

\[
A(3,j)=2^{j+3}-3.
\]

By level 4, each step applies an exponential function to the previous result. Subsequent levels grow far faster.

The purpose of this definition is to clarify the hierarchical structure. In practice, algorithm references may use other Ackermann variants, different indexing, or define it via a sequence of single-parameter functions. When comparing exact formulas, one must check the convention of the reference.

## 7. The inverse Ackermann function \(\alpha(n)\)

A commonly used conceptual definition takes the diagonal of the Ackermann hierarchy and inverts it:

\[
\boxed{\alpha(n)=
\min\{i\geq1:A(i,i)\geq n\}.}
\]

That is, \(\alpha(n)\) gives the smallest level index at which the diagonal Ackermann value has reached or exceeded \(n\).

Because \(A(i,i)\) grows extremely fast with \(i\), even a small index is enough to surpass very large values of \(n\). Therefore \(\alpha(n)\) grows extremely slowly.

With the definition above:

\[
A(1,1)=3,\qquad A(2,2)=7,\qquad A(3,3)=61.
\]

We can illustrate:

| Range of \(n\) | Value of \(\alpha(n)\) under this convention |
|---|---:|
| \(1\leq n\leq3\) | 1 |
| \(4\leq n\leq7\) | 2 |
| \(8\leq n\leq61\) | 3 |
| \(62\leq n\leq A(4,4)\) | 4 |

The subsequent thresholds are so large that expanding them into decimal digits is unnecessary to understand the meaning of the function.

### 7.1. Why must the variant be specified?

In textbooks and papers, the symbol \(\alpha(n)\) does not always use the exact same single definition. Some references use a single-parameter Ackermann function, some use two parameters, and some invert along the diagonal or along a different sequence of thresholds. Standard variants usually have equivalent growth behavior at the asymptotic level needed, yet specific values at a finite \(n\) can differ by a few units.

Therefore:

- When learning the concept, \(\alpha(n)\) can be understood as an extremely slow-growing inverse Ackermann function.
- When stating a precise theorem, one must use the definition chosen by that theorem.
- One should not compare two numerical values of \(\alpha(n)\) taken from two references with different conventions without checking the indexing.

### 7.2. Inverse function is not simple division

The name "inverse" does not mean \(\alpha(n)=1/A(n)\). It refers to the inverse relationship in growth level: if the Ackermann function only needs to grow to a very small level to surpass \(n\), the inverse function returns that level.

Similarly, \(\log^*n\) is also the number of steps inverting an iterated exponentiation process. Both are functions that count levels or numbers of transformations, not arithmetic reciprocals under division.

## 8. Conceptual comparison between \(\log^* n\) and \(\alpha(n)\)

Both functions grow extremely slowly, yet are constructed from different processes:

- \(\log^*n\) inverts the iterated logarithm process, corresponding to fixed-base power-tower thresholds.
- \(\alpha(n)\) inverts an Ackermann hierarchy, in which each level can grow faster than fixed iterated-power levels.

Under standard definitions commonly used in algorithm analysis, the inverse Ackermann function grows slower than the iterated logarithm. A conceptual mnemonic is:

\[
1\ \preceq\ \alpha(n)\ \preceq\ \log^*n
\ \prec\ \log n\ \prec\ n,
\]

where the relation between the inverse functions can vary according to exact conventions, while the key point is the extremely slow growth order compared to logarithmic and linear functions. Do not use this conceptual expression to deduce exact numerical thresholds unless the definition of \(\alpha\) has been fixed.

Both functions are mathematically unbounded. The fact that they remain small for all data sizes processable in applications does not make them constant functions in the asymptotic definition.

## 9. Typical application: disjoint-set data structure

A famous application of the inverse Ackermann function is the disjoint-set data structure, commonly called Disjoint Set Union (DSU) or Union-Find.

DSU manages a collection of elements partitioned into pairwise disjoint groups. It supports three basic operations:

- make_set(x): creates a set containing only the element \(x\).
- find(x): finds the representative of the set containing \(x\).
- union(x, y): merges the two sets containing \(x\) and \(y\).

DSU is useful when tracking connected components in a graph, checking whether two vertices belong to the same component, or merging groups as edges are processed.

### 9.1. Representation as a forest of trees

Each set is represented by a rooted tree. The root is the representative of the set; each node stores a link to its parent. If a node is the root, its parent points to itself.

The find(x) operation follows parent links up to the root. The union(x,y) operation finds the two roots and attaches one tree to the other if they differ.

Without controlling tree height, a sequence of unions can create a very skewed tree. Then a find operation might have to traverse many nodes, leading to time linear in the number of elements in the worst case.

### 9.2. Union by size or rank

One improvement is to always attach the smaller tree under the larger tree. One can use tree size or a quantity called rank to decide which root becomes the child.

With union by size, whenever the depth of a node increases, the size of the tree containing that node at least doubles. Since the size cannot exceed \(n\), tree depth is bounded by \(O(\log n)\).

Union by rank has a similar argument: rank increases only when two trees of equal rank are merged; the minimum number of nodes in a tree of rank \(r\) grows at least exponentially in \(r\). Thus the maximum rank is \(O(\log n)\).

Using union by size or rank alone already bounds tree height and gives \(O(\log n)\) worst-case time for find.

### 9.3. Path compression

Another improvement is path compression. When calling find(x), after locating the root, we update the parents of the visited nodes so that they point directly to the root.

Pseudocode:

~~~text
find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

After one find, nodes along the path have shorter links in subsequent finds. Combining path compression with union by rank or size yields very good amortized performance.

### 9.4. Amortized bound containing the inverse Ackermann function

With \(n\) elements and a sequence of \(m\) make_set, find, and union operations, the implementation using union by rank or size combined with path compression has a total amortized cost commonly described in the form:

\[
O\bigl(n+m\alpha(n)\bigr)
\]

under a common single-parameter convention. Some tighter analyses use the two-parameter inverse Ackermann function \(\alpha(m,n)\), so the exact formula can differ depending on definitions and operation models.

The meaning of the result is not that every individual operation always runs in exactly \(\alpha(n)\) steps. This is an amortized bound for the entire sequence of operations: some individual operations may cost more, yet the total work is bounded by the expression above.

### 9.5. Why is this a remarkable result?

Ignoring constants and initialization, the extra factor \(\alpha(n)\) grows so slowly as to be nearly constant at all practical data scales. That makes DSU with path compression and union by rank/size very effective in graph algorithms, such as Kruskal's algorithm for finding a minimum spanning tree.

However, the analysis still retains \(\alpha(n)\), because this function is not a mathematical constant. Writing \(O(m)\) may be a pragmatic description in a size-bounded context, yet does not replace the asymptotic theorem \(O(n+m\alpha(n))\) in general analysis.

## 10. Amortized analysis and the meaning of \(\alpha(n)\)

Amortized analysis evaluates the total cost of a sequence of operations and distributes that cost across the operations in the sequence. It is not synonymous with probabilistic average-case time.

In DSU, a single find may traverse many nodes. Yet after path compression, the structure is improved; later finds may traverse fewer nodes. Evaluating each operation in isolation ignores the cumulative benefit from earlier operations.

The proof of the inverse Ackermann bound uses a hierarchy of levels and analyzes how nodes can change parents or ranks over a sequence of operations. Higher levels of the Ackermann hierarchy grow very fast; the number of levels an element can pass through is bounded by the corresponding inverse function. Thus \(\alpha(n)\) appears as a very small factor in the total cost.

At a conceptual level, three points should be remembered:

1. The bound is for the entire sequence of operations and is amortized.
2. The two improvements — path compression and union by rank/size — are used together to achieve the very small bound.
3. The function \(\alpha(n)\) arises from the hierarchical structure in the proof, not because DSU code directly computes the Ackermann function.

There is no need to compute gigantic Ackermann values in order to use DSU. In the implementation, we only store parent and rank or size arrays; the inverse Ackermann function belongs to the theoretical analysis.

## 11. How to interpret expressions containing \(\log^* n\) and \(\alpha(n)\)

Suppose we have three algorithms with running times:

\[
T_1(n)=\Theta(n),
\]

\[
T_2(n)=\Theta(n\log^*n),
\]

\[
T_3(n)=\Theta(n\log n).
\]

Because \(\log^*n\) grows slower than \(\log n\), for sufficiently large \(n\):

\[
n\ \preceq\ n\log^*n\ \preceq\ n\log n.
\]

If we replace the \(\log^*n\) factor with \(\alpha(n)\) in a well-founded analysis:

\[
T_4(n)=\Theta(n\alpha(n)),
\]

this is still a function that grows faster than linear asymptotically if \(\alpha(n)\) is unbounded, yet the additional growth is very small. One should not conclude \(n\alpha(n)=\Theta(n)\), because that requires \(\alpha(n)=O(1)\), whereas \(\alpha(n)\) is unbounded as \(n\) approaches infinity.

A useful check is to divide the expression by \(n\):

\[
\frac{n\alpha(n)}{n}=\alpha(n).
\]

If \(\alpha(n)\) grows unboundedly, the ratio is unbounded; therefore \(n\alpha(n)\) does not belong to \(\Theta(n)\). Even though the growth rate is very slow, an asymptotic difference still exists.

## 12. How to read a theorem with the inverse Ackermann function

When encountering a statement like "a sequence of \(m\) operations takes \(O(n+m\alpha(n))\) time", check:

- Is \(n\) the initial number of elements or another input size?
- Which total operations does \(m\) count? Does it include make_set?
- Is the bound for total time or for a single operation?
- Is this a worst-case, expected, or amortized bound?
- Does DSU use both path compression and union by rank/size?
- Which variant does the author use to define \(\alpha(n)\)?

These questions help avoid applying a result valid for one data structure to another implementation missing the required conditions. For instance, using path compression alone without an appropriate union rule does not automatically yield the same bound as the theorem combining both techniques.

## 13. Common misconceptions

- **Confusing \(\log^*n\) with \(\log\log n\):** \(\log^*n\) continues taking logarithms until reaching the threshold, so the number of logarithms taken is not fixed.
- **Confusing log-star with the number of halvings:** repeated halving produces \(\Theta(\log n)\) steps; repeated logarithms produce \(\log^*n\) steps.
- **Treating \(\log^*n\) as a constant:** it is very small in practice yet still grows unboundedly mathematically.
- **Treating the Ackermann function as an ordinary exponential:** higher levels are built by iterating earlier levels and grow vastly faster.
- **Interpreting \(\alpha(n)\) as \(1/A(n)\):** this is a level-wise inverse of a hierarchy, not a simple arithmetic reciprocal.
- **Assuming every reference uses the same \(\alpha\):** definitions and indexing can differ; one must read the theorem's convention.
- **Saying each DSU operation always costs \(\alpha(n)\):** the famous bound is an amortized bound for a sequence of operations, not a claim of a tight bound for each individual call.
- **Omitting DSU conditions:** the result typically requires combining path compression with union by rank or size.
- **Replacing \(n\alpha(n)\) with \(n\) in asymptotic analysis:** this drops an unbounded factor, even though that factor grows very slowly.
- **Thinking Ackermann must be computed in the program:** this function usually appears only in complexity proofs and does not need to be computed when running the algorithm.

## 14. Procedure for recognizing and using both functions

When analyzing an algorithm with an unfamiliar growth expression, follow these steps:

1. **Identify the quantity being counted:** number of iterations, number of levels, number of operations, time, or memory.
2. **Check the transformation:** if each step takes the logarithm of the current value and stops at a threshold, check whether the step count is \(\log^*n\).
3. **Distinguish division from logarithm:** shrinking by a fixed ratio usually produces \(\log n\); repeated logarithms produce \(\log^*n\).
4. **Recognize the hierarchy:** if the proof uses a very fast-growing sequence of functions or multiple iterated levels, check whether the inverse Ackermann function is defined.
5. **Read the conventions:** note the base, stopping threshold, indexing, and inverse-function variant.
6. **Determine the scope of the bound:** distinguish a single operation from a total sequence of operations; check whether it is amortized analysis.
7. **Combine with the rest of the cost:** if the algorithm processes \(n\) elements and each element has extra cost \(\alpha(n)\), the total can be \(O(n\alpha(n))\).
8. **Preserve notation in the conclusion:** do not replace an unbounded growing function with a constant just because its practical values are small.

## 15. Self-check

**Question 1.** What quantity does \(\log^*n\) measure?

**Answer:** The number of consecutive fixed-base logarithms needed to bring the initial value down to no greater than the specified threshold, here 1.

**Question 2.** Under the base-2 definition in this lesson, what does \(\log^*16\) equal?

**Answer:** It equals 3, because \(16\to4\to2\to1\) requires three logarithms.

**Question 3.** Does a loop that repeatedly divides \(x\) by 2 until \(x\leq1\) have \(\log^*n\) iterations?

**Answer:** No. It has about \(\log_2n\) iterations. \(\log^*n\) counts the number of times the logarithm of the current value is taken.

**Question 4.** Why does the iterated logarithm grow very slowly?

**Answer:** Because for the number of logarithms to increase by one unit, the input must exceed a threshold created by raising 2 to the power of the previous threshold; these thresholds grow as a power tower.

**Question 5.** What does the inverse Ackermann function \(\alpha(n)\) represent conceptually?

**Answer:** It represents the smallest level in an extremely fast-growing Ackermann hierarchy at which the value at that level has reached or exceeded \(n\). Because the original hierarchy grows very fast, the inverse function grows extremely slowly.

**Question 6.** Why can different references give different numerical values for \(\alpha(n)\)?

**Answer:** Because there are multiple Ackermann function variants, indexing schemes, and ways of taking the inverse. When exact values are needed, the definition from the reference being read must be used.

**Question 7.** What does the \(O(n\alpha(n))\) bound of DSU usually apply to?

**Answer:** It describes the total amortized cost of a sequence of operations with union by rank or size combined with path compression, under a chosen inverse-Ackermann convention.

**Question 8.** Can \(n\alpha(n)\) be treated as \(\Theta(n)\) because \(\alpha(n)\) is usually very small?

**Answer:** No in general asymptotic analysis. \(\alpha(n)\) still grows unboundedly as \(n\) approaches infinity; small practical values do not turn it into a mathematical constant.

## Conclusion

\(\log^*n\) counts the number of consecutive logarithms needed to bring a value down to a fixed threshold; \(\alpha(n)\) is a form of inverse of the Ackermann hierarchy and grows even slower under standard conventions. Both appear in advanced analyses where the number of levels or amortized cost depends on very fast-growing hierarchies. When reading results, distinguish the iterated logarithm from halving, keep the inverse-function convention clear, and identify whether the bound applies to an individual operation or an entire sequence of operations. Although these functions are very small in applications, they are not asymptotically constant and must be retained properly in complexity expressions.
