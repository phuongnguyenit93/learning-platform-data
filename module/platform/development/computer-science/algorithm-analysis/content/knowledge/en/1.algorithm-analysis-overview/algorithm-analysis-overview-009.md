# Terminology map: upper bound, lower bound, asymptotic, expected, and amortized

When evaluating an algorithm, we need to answer several different questions: how fast does running time grow as the input gets larger, what cost level can we guarantee will not be exceeded, what limit must every algorithm in a model obey, and how is the average cost of a sequence of operations computed? The terms **upper bound**, **lower bound**, **asymptotic**, **expected**, and **amortized** help express those questions precisely.

These terms are related yet not interchangeable. Asymptotic notation describes growth relationships between functions. Expectation describes an average value over a probability distribution. Amortized analysis bounds the total cost of a sequence of operations. To read or write a complexity conclusion properly, one must first know which cost function, which inputs, which execution model, and which type of guarantee the conclusion refers to.

## 1. Learning objectives

After this lesson, you can:

- Distinguish upper bound \(O\), lower bound \(\Omega\), tight bound \(\Theta\), strict upper bound \(o\), and strict lower bound \(\omega\).
- Understand the meaning of ignoring constant factors and lower-order terms when examining asymptotic growth.
- Distinguish best-case, worst-case, average-case, and expected time.
- Identify which probability distribution is used when a result speaks of expectation.
- Explain why expected time and amortized time are two different concepts.
- Recognize three amortized analysis methods: aggregate, accounting, and potential.
- Read a complexity conclusion and verify which bound, case, and model it describes.

## 2. Cost functions and asymptotic growth

Before using notation, identify the quantity being measured. Let \(n\) be input size and \(T(n)\) be the number of work units the algorithm performs on an input of size \(n\). Depending on the problem, \(T(n)\) can count comparisons, assignments, arithmetic operations, memory accesses, or another cost unit.

In algorithm analysis models, we usually assume each basic operation has constant cost. Then, operation count serves as a proxy for running time. For real algorithms, time also depends on the processor, compiler, cache, OS, data, and implementation. Asymptotic results indicate growth trends by input scale; they do not predict exact milliseconds on a specific machine.

**Asymptotic growth** studies function behavior when \(n\) is sufficiently large. For instance, if:

\[
T(n)=3n^2+12n+40,
\]

then as \(n\) increases, the \(3n^2\) term dominates the remaining terms. We can describe the growth rate using \(\Theta(n^2)\). The coefficient \(3\), coefficient \(12\), and constant term \(40\) still affect real-world time, yet do not change the asymptotic growth class.

An asymptotic conclusion must always be tied to a size variable and a cost function. For example, \(O(n\log n)\) is meaningful when we know whether \(n\) measures elements, bits, vertices, or another quantity. If the input has multiple independent parameters, such as vertex count \(V\) and edge count \(E\), keep both parameters when they affect cost.

## 3. Upper bound \(O\), lower bound \(\Omega\), and tight bound \(\Theta\)

The three most common notations are \(O\), \(\Omega\), and \(\Theta\). They describe relationships between non-negative functions when input size is sufficiently large.

### 3.1. Asymptotic upper bound — Big-O

For non-negative functions \(f(n)\) and \(g(n)\), we write:

\[
f(n)\in O(g(n))
\]

if there exist two constants \(c>0\) and \(n_0\) such that:

\[
0\le f(n)\le c\,g(n)
\qquad\text{for all }n\ge n_0.
\]

In other words, from a sufficiently large size onward, \(f(n)\) does not exceed \(g(n)\) multiplied by a constant factor.

For example, consider:

\[
f(n)=3n^2+12n+40.
\]

For \(n\ge1\), we have \(12n\le12n^2\) and \(40\le40n^2\), so:

\[
f(n)\le55n^2.
\]

Therefore:

\[
f(n)\in O(n^2).
\]

We can also say \(f(n)\in O(n^3)\), because \(n^2\le n^3\) when \(n\ge1\). However, \(O(n^3)\) is a looser upper bound. If we can prove the \(O(n^2)\) bound, that conclusion is more useful for evaluating growth rate.

**Big-O is a type of upper bound, not automatically the worst case.** We can use \(O\) for best-case, worst-case, average-case, expected time, memory, or any function being examined. The phrase “worst-case time \(O(n^2)\)” combines two pieces of information: the function examined is worst-case cost, and \(O(n^2)\) is an upper bound on that function.

### 3.2. Asymptotic lower bound — Big-Omega

We write:

\[
f(n)\in\Omega(g(n))
\]

if there exist two constants \(c>0\) and \(n_0\) such that:

\[
0\le c\,g(n)\le f(n)
\qquad\text{for all }n\ge n_0.
\]

This means \(f(n)\) grows at least as fast as \(g(n)\), up to a constant factor on the lower-bound side.

With:

\[
f(n)=3n^2+12n+40,
\]

we immediately have \(f(n)\ge3n^2\) for all \(n\ge1\). Thus:

\[
f(n)\in\Omega(n^2).
\]

A weaker lower bound can still be true. For instance \(f(n)\in\Omega(n)\), yet \(\Omega(n^2)\) describes this function's growth rate more closely.

### 3.3. Asymptotically tight bound — Big-Theta

We write:

\[
f(n)\in\Theta(g(n))
\]

if there exist constants \(c_1,c_2>0\) and \(n_0\) such that:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\qquad\text{for all }n\ge n_0.
\]

Thus, \(g(n)\) is both a lower bound and an upper bound on \(f(n)\), within constant factors. One can understand:

\[
f(n)\in\Theta(g(n))
\iff
f(n)\in O(g(n))
\text{ and }
f(n)\in\Omega(g(n)).
\]

With the example above:

\[
3n^2\le3n^2+12n+40\le55n^2
\qquad(n\ge1),
\]

so:

\[
\boxed{f(n)\in\Theta(n^2)}.
\]

When saying “the function has quadratic growth rate”, \(\Theta(n^2)\) usually expresses this more clearly than a mere upper bound \(O(n^2)\), because it gives both upper and lower bounds of the same order.

### 3.4. Strict bounds — little-o and little-omega

Besides the three main notations, there are two notations used to say one function grows strictly slower or faster than another.

We write:

\[
f(n)\in o(g(n))
\]

if for every constant \(c>0\), there exists \(n_0\) such that:

\[
0\le f(n)<c\,g(n)
\qquad(n\ge n_0).
\]

The notation \(o(g(n))\) means \(f\) is strictly smaller than \(g\) in growth rate. Examples:

\[
n\in o(n^2),\qquad \log n\in o(n).
\]

Similarly:

\[
f(n)\in\omega(g(n))
\]

if for every \(c>0\), from a sufficiently large size onward:

\[
f(n)>c\,g(n).
\]

Examples:

\[
n^2\in\omega(n),\qquad n\log n\in\omega(n).
\]

If the functions are positive and the limit exists, ratios can be used to test:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=
\begin{cases}
0 &\Rightarrow f(n)\in o(g(n)),\\
c,\ 0<c<\infty &\Rightarrow f(n)\in\Theta(g(n)),\\
+\infty &\Rightarrow f(n)\in\omega(g(n)).
\end{cases}
\]

If the ratio limit does not exist, one cannot conclude from the table above alone; return to the definitions or use another method.

### 3.5. Comparison table

| Notation | Meaning | Question answered |
|---|---|---|
| \(O(g(n))\) | Asymptotic upper bound | No faster than what level does the function grow, up to a constant factor? |
| \(\Omega(g(n))\) | Asymptotic lower bound | At least at what level does the function grow? |
| \(\Theta(g(n))\) | Upper and lower bounds of the same order | With which function does the function share the same growth rate order? |
| \(o(g(n))\) | Strict upper bound | Does the function grow asymptotically slower than \(g(n)\)? |
| \(\omega(g(n))\) | Strict lower bound | Does the function grow asymptotically faster than \(g(n)\)? |

These notations are relationships between functions. They do not by themselves say whether an algorithm is correct, nor which input case is being examined.

## 4. How to read complexity conclusions

A meaningful conclusion needs to specify at least three factors:

1. **Measured quantity:** time, memory, comparisons, I/O accesses, or another resource.
2. **Input case or probability model:** best, worst, average under which distribution, or expected under which random choices.
3. **Bound type:** upper bound, lower bound, or tight bound.

For example, the sentence “the algorithm has \(O(n^2)\) complexity” does not clarify which function is being bounded. The sentence “the algorithm's worst-case running time is \(O(n^2)\) in the model where each comparison has constant cost” provides much more information.

### 4.1. Best, worst, and average cases

For the set of inputs of size \(n\), let \(C(x)\) be the cost when the algorithm processes specific input \(x\). We can define:

- Best-case cost is the minimum value of \(C(x)\) over inputs of size \(n\).
- Worst-case cost is the maximum value of \(C(x)\) over inputs of size \(n\).
- Average-case cost is the expectation of \(C(x)\) under a specified input distribution.

Notation:

\[
T_{\mathrm{best}}(n)=\min_{|x|=n}C(x),
\]

\[
T_{\mathrm{worst}}(n)=\max_{|x|=n}C(x),
\]

and if \(X_n\) is a random input following distribution \(P_n\):

\[
T_{\mathrm{avg}}(n)=\mathbb{E}_{X_n\sim P_n}[C(X_n)].
\]

Best and worst cases consider only inputs of the same size under the chosen model. The average case must state the distribution clearly; without a distribution, the concept of “average” is not fully defined.

### 4.2. Example: linear search

Consider an array of \(n\) elements and linear search from start to end. Counting comparisons:

- Target found at the first position: one comparison, so best-case cost is \(\Theta(1)\).
- Target at the last position or absent from the array: at most \(n\) comparisons, so worst-case cost is \(\Theta(n)\).
- If the element is guaranteed to be in the array and its position is uniformly distributed among the \(n\) positions, the expected number of comparisons is:

\[
\mathbb{E}[C]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
=\Theta(n).
\]

If a query fails and the algorithm always scans the entire array, the cost is \(n\). If the query distribution mixes successful and unsuccessful cases, the expectation depends on the probability of each case.

This example shows that the same algorithm can have \(\Theta(1)\) best-case time, \(\Theta(n)\) worst-case time, and \(\Theta(n)\) average-case time under a specific distribution. There is no contradiction: the conclusions describe different cost functions.

## 5. Expectation and expected running time

Expectation is a probability-weighted average value. For a discrete random variable \(X\), expectation is computed as:

\[
\mathbb{E}[X]=\sum_x x\,\Pr(X=x).
\]

If a continuous random variable has probability density \(p(x)\), expectation is expressed as an integral:

\[
\mathbb{E}[X]=\int_{-\infty}^{+\infty}x\,p(x)\,dx,
\]

when the integral exists.

In algorithm analysis, the random variable can be the input, internal random choices of the algorithm, or both. Therefore, one must state clearly the source of randomness.

### 5.1. Expectation over an input distribution

If the algorithm is deterministic yet inputs are drawn randomly from a distribution \(P_n\), we compute:

\[
\mathbb{E}_{X_n\sim P_n}[T(X_n)].
\]

This is usually the average time over the input distribution. The linear search example above has expected time \((n+1)/2\) when the target position is uniformly distributed and always present.

If the distribution changes, the result can change. An algorithm may perform well on common data yet have a very expensive worst case. Thus, an average-case conclusion is valid only within the scope of the stated probabilistic assumptions.

### 5.2. Expectation over the algorithm's random choices

A randomized algorithm may use a random number generator to pick pivots, sample, permute data, or decide the next step. While keeping input \(x\) fixed, running time can still vary with random outcomes \(R\):

\[
\mathbb{E}_{R}[T(x,R)].
\]

For example, randomized Quicksort selects pivots via a random rule. Under standard analysis on \(n\) distinct keys counting comparisons, the expected number of comparisons is of order \(\Theta(n\log n)\). However, there still exist sequences of pivot choices leading to very unbalanced partitions and \(\Theta(n^2)\) time. An expected result does not eliminate the possibility of worst-case occurrences.

### 5.3. Expectation is not a guarantee for every individual run

Suppose expected running time is \(O(n\log n)\). That says on average under the specified expectation, cost is bounded by a function of order \(n\log n\). It does not say every single run finishes in \(O(n\log n)\).

To describe the risk of individual runs, one sometimes needs exceedance probabilities, tail bounds, or high-probability guarantees. For instance, Markov's inequality for a non-negative random variable \(X\):

\[
\Pr(X\ge t)\le\frac{\mathbb{E}[X]}{t}
\qquad(t>0).
\]

This is a probability bound derived from expectation; it does not replace a full analysis of the running-time distribution.

## 6. Algorithm lower bounds and problem lower bounds

Lower bounds have two common usages that must be clearly distinguished.

**An algorithm's lower bound** speaks about the cost a specific algorithm incurs. For example, if the worst-case time of algorithm \(A\) is \(T_A(n)\) and we prove \(T_A(n)\in\Omega(n)\), that says the worst-case cost of algorithm \(A\) itself is at least linear.

**A problem's lower bound** speaks about all algorithms belonging to a defined computation model. For example, in the comparison-based sorting model, for \(n\) distinct keys, every correct algorithm requires \(\Omega(n\log n)\) comparisons in the worst case. This is a lower bound of the problem class in that model. It does not apply unchanged to every model; for example, an algorithm may exploit a bounded integer key domain using methods not solely based on comparisons.

When placing a problem lower bound alongside an algorithm upper bound, we can assess whether the algorithm has reached the theoretical limit. If an algorithm has an \(O(n\log n)\) upper bound and the problem has an \(\Omega(n\log n)\) lower bound in the same model, the algorithm achieves the asymptotically optimal order in that model.

Check assumptions before comparing: input types, output requirements, computation model, measured resource, and case examined must be compatible. If assumptions differ, two bounds may not form a valid optimality conclusion.

## 7. Amortized analysis

Amortized analysis studies the cost of a **sequence of operations**. An individual operation can be very expensive, yet if expensive operations occur infrequently, the average cost across the whole sequence can still be well bounded.

Suppose a data structure receives a sequence of \(m\) operations:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Let \(c_i\) be the actual cost of the \(i\)-th operation. Amortized analysis finds a bound for:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

If for every valid operation sequence of length \(m\), we prove:

\[
C(\sigma)\le K m
\]

for a constant \(K\), then the average amortized cost per operation is \(O(1)\).

The key point is that this bound applies to every valid sequence under the stated model. It does not require assuming operations are chosen randomly. An individual operation can still take \(\Theta(n)\), as long as the sequence's total cost is controlled.

### 7.1. Example: appending to a dynamic array

A dynamic array has finite capacity. When space remains, appending an element only writes to the next cell, costing \(O(1)\). When the array is full, the data structure allocates a larger memory region, copies the old elements to the new region, and then appends the element. A single expansion can take \(\Theta(n)\).

Suppose initial capacity is \(1\), and capacity doubles whenever full. Consider a sequence of \(m\) appends.

The numbers of copies across expansions do not exceed:

\[
1,\ 2,\ 4,\ 8,\ \ldots,\ 2^k,
\]

with \(2^k<m\). Total elements copied is bounded by a geometric sum:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1
<2m.
\]

Besides copying cost, each append writes one new element, totaling \(m\) writes. Thus total cost of \(m\) appends is \(O(m)\), and amortized cost per append is:

\[
\boxed{O(1)}.
\]

This does not mean every append costs constant time. An append that fills and expands the array can still take \(\Theta(n)\). The \(O(1)\) conclusion speaks about amortized average cost over a sequence of operations.

## 8. Three methods of amortized analysis

There are three common methods to prove amortized bounds. Each expresses the same goal from a different perspective.

### 8.1. Aggregate method

We directly sum the cost of the entire sequence of operations and divide by the number of operations.

If every sequence of \(m\) operations satisfies:

\[
\sum_{i=1}^{m}c_i\le K m,
\]

then the amortized cost of each operation does not exceed \(K\) on average over the sequence.

For dynamic arrays, total elements copied across all capacity increases is less than \(2m\), while \(m\) writes of new elements add linear cost. Hence total cost is \(O(m)\). This method is simple when total cost can be computed directly via a sum or series.

### 8.2. Accounting method

We assign an amortized charge to each operation. The charge may exceed the actual cost of the current operation; the surplus is kept as credit to pay for expensive future operations.

For dynamic arrays, we can charge three units of credit per append:

- One unit pays for writing the new element.
- The remaining two units are kept as credit.

When the array is full at capacity \(C\), there are \(C\) old elements to copy. Previous appends have accumulated enough credit to pay the copying cost under this rule. Since each operation is charged only a constant fee, total amortized charge of \(m\) operations is \(O(m)\).

An accounting proof must ensure accumulated credit is always non-negative and every actual cost is paid. If the account ever goes negative, that fee assignment has not proved the desired bound.

### 8.3. Potential method

The potential method assigns to the data structure's state a value \(\Phi\), called potential. Potential represents work stored up or usable to pay future costs.

If the state before operation \(i\) has potential \(\Phi_{i-1}\), the state after the operation has potential \(\Phi_i\), and actual cost is \(c_i\), we define amortized cost:

\[
\widehat c_i=c_i+\Phi_i-\Phi_{i-1}.
\]

Summing over \(m\) operations:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat c_i
&=\sum_{i=1}^{m}c_i+
\sum_{i=1}^{m}(\Phi_i-\Phi_{i-1})\\
&=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0.
\end{aligned}
\]

The intermediate potential terms telescope. If initial potential is fixed and potential is always non-negative, then:

\[
\sum_{i=1}^{m}c_i
\le
\sum_{i=1}^{m}\widehat c_i+\Phi_0.
\]

Hence, if every amortized cost is bounded by a constant, total actual cost of the sequence is linear in \(m\).

For a dynamic array increasing capacity only by doubling, let \(s\) be the current element count and \(C\) be capacity. We can use the potential function:

\[
\Phi=2s-C+1
\]

for states starting at capacity \(1\) and performing only appends. This function is non-negative on reachable states of the append process: initially \(s=0,C=1\), so \(\Phi=0\); after each expansion, element count exceeds half the new capacity, and between expansions potential keeps increasing.

- If the array has space, actual cost is \(1\), element count increases by one, and capacity stays unchanged. Potential increases by \(2\), so amortized cost is \(1+2=3\).
- If the array is full with capacity \(C\), appending copies \(C\) elements and writes the new element, so actual cost is \(C+1\). After the operation, capacity is \(2C\) and element count is \(C+1\). Potential changes from \(C+1\) to \(3\), i.e., decreases by \(C-2\). Amortized cost is:

\[
(C+1)+(3-(C+1))=3.
\]

Thus each operation has amortized cost at most \(3\) in this cost-counting model. Total cost of \(m\) appends is \(O(m)\).

The potential function is not a physical quantity; we choose it to make the proof convenient. A valid potential function needs to be defined on relevant states and satisfy initial conditions, non-negativity or an appropriate lower bound, and accurate potential-change calculations.

## 9. Distinguishing expectation and amortization

These two concepts are easily confused because both can produce an “average” number over many operations or many runs.

| Criterion | Expected time | Amortized cost |
|---|---|---|
| Source of averaging | Probability distribution on inputs or random choices | Total cost over a sequence of operations |
| Needs probability? | Yes, random variable and distribution must be defined | No |
| What does the guarantee state? | Expected value of cost | Bound on total cost of every valid sequence under assumptions |
| Single run or isolated operation | Can far exceed expectation | Can be costlier than amortized cost |
| Example | Random pivot in Quicksort | Expanding a dynamic array when full |

Suppose a data structure has an operation that occasionally takes \(\Theta(n)\) to expand an array. Amortized analysis can prove any sequence of \(m\) appends costs \(O(m)\), without probability. If another algorithm picks a random pivot, its expected time is computed by averaging over random choices.

An algorithm can require both analyses at the same time. For example, a randomized data structure may have an amortized bound for operation sequences plus an expectation over random choices. Then, state clearly which bound comes from operation sequences and which bound comes from probability.

## 10. Common misconceptions

- **Equating \(O\) with worst case.** \(O\) is only an upper bound on a function. State clearly whether that function is best-case, worst-case, average-case, expected time, or memory.
- **Using \(O\) as if it is always a tight bound.** \(f(n)\in O(n^3)\) does not mean \(f(n)\in\Theta(n^3)\). To conclude a tight bound, both upper and lower bounds of the same order are needed.
- **Thinking an algorithm lower bound is a problem lower bound.** An algorithm's bound speaks only about that algorithm; a problem's bound must apply to every algorithm in the stated model.
- **Speaking of average time without specifying a distribution.** Averaging over uniform data, realistic data, or algorithm random choices can yield different results.
- **Treating expected time as a per-run limit.** Expectation does not prevent some runs from incurring high cost.
- **Treating amortized cost as actual per-operation cost.** One operation can be much more expensive; what is bounded is total cost over the sequence.
- **Using the word “average” for amortization as if probability were involved.** Amortized analysis needs no probability distribution; dividing total cost by operation count interprets the sequence upper bound.
- **Ignoring the computation model.** A lower bound in the comparison model does not automatically apply to models with stronger operations or different input assumptions.
- **Ignoring the measured resource.** Time, memory, comparisons, and disk accesses can have different complexity functions.

## 11. Process for reading and writing a complexity conclusion

When encountering a conclusion in literature or analyzing on your own, check in sequence:

1. **Identify the input.** What quantity does \(n\) measure? Are there extra parameters such as edges, bits, or queries?
2. **Identify the resource.** Does the conclusion measure time, memory, comparisons, I/O, or another cost?
3. **Identify the function examined.** Is it the cost of a specific input, best, worst, average, or expected?
4. **Identify probabilistic assumptions.** If using expectation, which random variable is averaged and over which distribution?
5. **Identify the bound type.** \(O\) for upper bound, \(\Omega\) for lower bound, \(\Theta\) for tight bound; \(o\) and \(\omega\) are strict bounds.
6. **If amortized, identify the operation sequence.** To which valid sequences does the total cost bound apply and of what length?
7. **Check the model.** Do assumptions on operations, data representation, machine, and execution match the conclusion?

A good conclusion can be written as:

> In the model where each comparison has constant cost, the worst-case time of this sorting algorithm is \(\Theta(n\log n)\) comparisons.

Or:

> For a dynamic array growing capacity by doubling, every sequence of \(m\) append operations has total cost \(O(m)\), so the amortized cost per operation is \(O(1)\).

Or:

> For a fixed input and pivots chosen independently at random per the stated rule, the expected number of comparisons of the algorithm is \(O(n\log n)\).

Each sentence clearly identifies the object, case or assumption, resource, and bound type.

## 12. Self-check exercises

### Exercise 1: Distinguishing notations

Given:

\[
f(n)=5n^2+7n+9.
\]

Choose the true conclusions among the following:

- \(f(n)\in O(n^2)\).
- \(f(n)\in\Omega(n^2)\).
- \(f(n)\in\Theta(n^2)\).
- \(f(n)\in o(n^2)\).

**Solution.** The first three conclusions are true: for sufficiently large \(n\), \(f(n)\) is bounded above and below by constant multiples of \(n^2\), so \(f(n)\in\Theta(n^2)\). The last conclusion is false because:

\[
\lim_{n\to\infty}\frac{5n^2+7n+9}{n^2}=5\ne0.
\]

### Exercise 2: Is Big-O always worst case?

A document writes that an algorithm's best-case time is \(O(n)\). Is this statement wrong?

**Solution.** Not wrong in terms of notation. \(O(n)\) is an upper bound on the best-case time function. However, one should check whether the author meant a tight bound. If best-case time is actually \(\Theta(n)\), the lower bound should also be stated to express the growth order accurately.

### Exercise 3: Computing average time of linear search

An element is guaranteed to be in an \(n\)-element array and its position is uniformly distributed. Compute the expected number of comparisons.

**Solution.** The position can be \(1,2,\ldots,n\), each with probability \(1/n\). Hence:

\[
\mathbb{E}[C]
=\sum_{i=1}^{n}i\cdot\frac1n
=\frac{n(n+1)}{2n}
=\frac{n+1}{2}.
\]

The expected number of comparisons is \(\Theta(n)\).

### Exercise 4: Expected or amortized?

An append to a dynamic array usually costs one write, yet occasionally must copy the entire array when increasing capacity. We prove every sequence of \(m\) appends costs \(O(m)\). Is this expected or amortized analysis?

**Solution.** This is amortized analysis. The proof applies to every valid sequence of operations and uses no probability. A single isolated append can still take \(\Theta(n)\).

### Exercise 5: Problem lower bound

A comparison-based sorting algorithm has worst-case time \(O(n\log n)\). In the comparison model, the lower bound of sorting is \(\Omega(n\log n)\). Can we conclude the algorithm is asymptotically optimal in this model?

**Solution.** Yes, if the algorithm satisfies the problem correctly and both results use the same model, input type, and worst case. The algorithm's upper bound and the problem's lower bound have the same \(n\log n\) order, so the algorithm's worst-case time is \(\Theta(n\log n)\), achieving the optimal order in the comparison model.

## 13. Conclusion

The notations \(O\), \(\Omega\), and \(\Theta\) describe upper bounds, lower bounds, and tight bounds of cost functions. The notations \(o\) and \(\omega\) express strict growth relationships. They are meaningful only when the function, size variable, and measured resource are clearly defined.

Best, worst, and average cases define how inputs are chosen to form the cost function. Expectation requires a concrete probability model. Amortized analysis bounds total cost over a sequence of operations and needs no probability. When reading a conclusion about an algorithm, always ask: which function is being examined, which bound is being asserted, and which assumptions does the conclusion rest on?
