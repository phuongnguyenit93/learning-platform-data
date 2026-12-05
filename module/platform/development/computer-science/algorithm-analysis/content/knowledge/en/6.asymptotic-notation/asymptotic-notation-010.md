# Uniform bounds when multiple parameters vary together

*Chapter: Asymptotic Notation*

When analyzing algorithms, we often write the running time as \(T(n)\) and drop constant coefficients in asymptotic notation. This notation is convenient when the input size is described by a single parameter. However, many problems depend simultaneously on multiple quantities: \(n\) elements and \(m\) queries, \(V\) vertices and \(E\) edges, a text of length \(n\) and a pattern of length \(m\), or main data of size \(n\) together with an auxiliary parameter \(k\).

In that case, the statement "\(T(n,m)=O(n)\) when holding \(m\) fixed" differs from the statement "\(T(n,m)=O(n)\) with a common constant for all allowed \(m\)". The difference lies in whether the hidden constant and the threshold where the bound begins to apply can depend on the other parameter. If that parameter can also grow with the input, hiding it inside the \(O\) notation can lead to a false conclusion.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while also considering lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Understanding uniform bounds helps state cost limits that are valid across the entire input domain, even when multiple parameters vary together.

## 1. Why care about uniformity?

Asymptotic notation hides coefficients that do not depend on the size under consideration. If there is only one parameter \(n\), the statement:

\[
T(n)=O(f(n))
\]

means there exist constants \(C>0\) and \(n_0\) such that:

\[
T(n)\le C f(n)\qquad\text{for all }n\ge n_0.
\]

When there is an additional parameter \(m\), one must ask: are \(C\) and \(n_0\) allowed to depend on \(m\)?

- If \(m\) is fixed before \(n\) grows, we may allow the constant and threshold to depend on that fixed value.
- If \(m\) is part of the input and can grow along with \(n\), the bound needs a common constant independent of \(m\) on the domain under consideration.
- If the specification constrains \(m\) in terms of \(n\), such as \(1\le m\le n\), a uniform bound must hold for all \(m\) in that constrained domain.

Uniformity matters because algorithm analysis usually must guarantee cost for all valid inputs of a given size. A bound that only holds when the auxiliary parameter is held fixed may fail to describe the case where that parameter grows.

## 2. Pointwise single-parameter bounds and uniform bounds

Consider a cost function \(T(n,m)\), where \(n\) is the primary size and \(m\) is an additional parameter.

### 2.1. Pointwise bound for each fixed m

We say \(T(n,m)=O(f(n))\) for each fixed \(m\) if:

\[
\forall m\ \exists C_m>0,\ n_m\
\forall n\ge n_m:\quad
T(n,m)\le C_m f(n).
\]

The order of quantifiers is crucial: first choose \(m\), and only then choose the constant \(C_m\) and threshold \(n_m\). Both can depend on \(m\).

### 2.2. Uniform bound in m

We say \(T(n,m)=O(f(n))\) **uniformly in \(m\)** on the parameter domain \(D\) if there exists a single pair of constants \(C>0,n_0\) such that:

\[
\exists C>0,\ n_0\
\forall n\ge n_0,\ \forall m\in D_n:\quad
T(n,m)\le C f(n).
\]

Here \(D_n\) is the set of allowed values of \(m\) corresponding to size \(n\). Both \(C\) and \(n_0\) must be independent of \(m\). This is the core distinction: the bound must hold simultaneously for all valid auxiliary parameters.

If the parameter domain does not depend on \(n\), one can simply write \(m\in D\). If the domain is \(1\le m\le n\), state that condition explicitly to avoid confusing it with the case where \(m\) is fixed.

### 2.3. Comparing quantifier order

| Statement type | Quantifier order | Constant and threshold |
|---|---|---|
| Pointwise bound for each \(m\) | \(\forall m\ \exists C_m,n_m\ \forall n\ge n_m\) | May depend on \(m\) |
| Uniform bound in \(m\) | \(\exists C,n_0\ \forall n\ge n_0,\forall m\in D_n\) | Independent of \(m\) |

A uniform bound is stronger than a pointwise bound on the same parameter domain: if a bound holds uniformly, it holds for each fixed \(m\). The converse does not necessarily hold.

## 3. Example: T(n,m)=nm

Consider:

\[
T(n,m)=nm,\qquad n\ge1,\ m\ge1.
\]

If \(m\) is held fixed, we have:

\[
T(n,m)=m n=O(n).
\]

In this statement, the hidden constant is \(C_m=m\). For \(m=3\), one can choose \(C_3=3\); for \(m=1000\), one can choose \(C_{1000}=1000\).

However, if \(m\) is allowed to grow along with \(n\), there exists no common constant \(C\) such that \(nm\le Cn\) for all \(m\). Dividing both sides by \(n>0\), that condition requires \(m\le C\), contradicting that \(m\) is unbounded.

On the domain \(1\le m\le n\), choosing \(m=n\) gives:

\[
T(n,n)=n^2.
\]

Therefore there is no uniform \(O(n)\) bound on this domain. A true and uniform bound is:

\[
T(n,m)=O(nm).
\]

If wanting to use only \(n\) as the primary parameter on the domain \(m\le n\), the worst case is:

\[
\max_{1\le m\le n}T(n,m)=n^2,
\]

so \(T(n,m)=O(n^2)\) uniformly for \(m\le n\).

This example shows that an expression can be \(O(n)\) when \(m\) is fixed, yet \(O(n^2)\) in the worst case when \(m\le n\).

## 4. Both the constant and the threshold must be independent

When saying a bound is uniform, not only the constant \(C\) but also the threshold \(n_0\) must be chosen independently of the auxiliary parameter.

Consider:

\[
T(n,m)=n+m,\qquad n,m\ge1.
\]

For each fixed \(m\), when \(n\ge m\):

\[
n+m\le 2n.
\]

Therefore \(T(n,m)=O(n)\) for each fixed \(m\); we can use the constant \(C=2\), yet the threshold \(n_m=m\) depends on \(m\).

On the domain of all \(m\ge1\), there is no common threshold \(n_0\) to guarantee \(n+m\le2n\) for all \(m\), because for any \(n\) one can choose \(m>n\). Thus the \(O(n)\) bound is not uniform on this domain.

If the specification restricts \(m\le n\), then:

\[
n+m\le2n
\]

holds for all \(n\ge1\) and all valid \(m\). In that case \(O(n)\) is a uniform bound.

When checking an asymptotic statement, verify both conditions: is the hidden constant shared, and is the starting threshold shared?

## 5. The parameter domain determines which bound holds

A function \(T(n,m)\) does not have a single unique uniform bound until the domain of valid \((n,m)\) pairs is specified. The same expression can have different bounds on different domains.

Reconsider \(T(n,m)=nm\):

| Parameter domain | Uniform bound in n |
|---|---|
| \(m=1\) | \(\Theta(n)\) |
| \(1\le m\le 10\), with 10 as a constant | \(\Theta(n)\) |
| \(1\le m\le n^{1/2}\) | \(O(n^{3/2})\) |
| \(1\le m\le n\) | \(\Theta(n^2)\) for worst-case bound |
| \(1\le m\le n^2\) | \(O(n^3)\) for worst-case bound |
| \(m\) unbounded independently of n | No bound solely in n over the entire domain |

Each row considers a different set of inputs. One must not take a bound from a narrow domain and apply it to a wider domain.

### 5.1. Domain with polynomial relation

If \(m\le n^\alpha\) with \(\alpha\ge0\), then:

\[
nm\le n^{1+\alpha}.
\]

Therefore \(T(n,m)=nm\) has a uniform \(O(n^{1+\alpha})\) bound on that domain. The constant in the bound does not depend on \(m\).

### 5.2. Domain with logarithmic relation

If \(m\le\log n\), then:

\[
nm\le n\log n.
\]

Therefore \(nm=O(n\log n)\) uniformly on this domain. If one only knows \(m\) is "usually small" without a constraint in the specification, this bound cannot be used as a guarantee.

## 6. Uniform bounds with multiple auxiliary parameters

Suppose an algorithm depends on \(n\) and a parameter vector:

\[
\boldsymbol{\theta}=(m,k,r).
\]

We can describe the valid parameter domain as a function of the primary size:

\[
D_n=\{(m,k,r):\text{problem conditions are satisfied}\}.
\]

The bound \(T(n,\boldsymbol{\theta})=O(f(n))\) is uniform over the family of domains \(D_n\) if there exist \(C>0,n_0\) such that:

\[
\forall n\ge n_0,\ \forall\boldsymbol{\theta}\in D_n:
\quad T(n,\boldsymbol{\theta})\le C f(n).
\]

The constant and threshold must not depend on any component of the parameter vector. If multiple primary parameters grow independently, all can be kept in the function, such as \(T(n,m,k)=O(f(n,m,k))\), requiring a common constant over the domain of valid triples.

### 6.1. Example with two input sizes

An algorithm receives two arrays of lengths \(n\) and \(m\), scanning both exactly once. If processing each element takes constant cost, the time is:

\[
T(n,m)=c_0+c_1n+c_2m.
\]

We have:

\[
T(n,m)=O(n+m)
\]

uniformly over all \(n,m\ge1\), because a sufficiently large constant independent of \(n,m\) can be chosen.

If the specification states \(m\le n\), we further have \(T(n,m)=O(n)\) uniformly. If there is no relationship between the two lengths, \(n+m\) must be kept to describe the total size.

### 6.2. Example with three loops

~~~python
def xu_ly(A, B, C):
    for a in A:
        for b in B:
            for c in C:
                thao_tac_hang_so(a, b, c)
~~~

Let the lengths of the three lists be \(n,m,k\), respectively. If **thao_tac_hang_so** has cost bounded by a constant independent of the elements and list sizes, the number of calls is \(nmk\). Therefore:

\[
T(n,m,k)=\Theta(nmk)
\]

uniformly over all tuples of positive sizes. If the inner body compares strings of maximum length \(L\), the constant-cost assumption no longer holds; the bound must include \(L\), for example \(O(nmkL)\) in the worst case.

## 7. Uniform bounds for O, Ω, and Θ

Uniformity applies to all three asymptotic notations.

### 7.1. Uniform O

\[
T(n,m)=O(f(n,m))
\]

uniformly on domain \(D\) if there exist shared \(C,n_0\) such that:

\[
T(n,m)\le C f(n,m)
\]

for all valid pairs in the domain and all sufficiently large sizes according to the chosen convention.

### 7.2. Uniform Ω

\[
T(n,m)=\Omega(g(n,m))
\]

uniformly if there exist shared \(c>0,n_0\) such that:

\[
T(n,m)\ge c g(n,m)
\]

across the entire parameter domain under consideration. A uniform lower bound asserts that every valid choice of parameters requires at least the corresponding amount of work.

### 7.3. Uniform Θ

\[
T(n,m)=\Theta(f(n,m))
\]

uniformly if there exist two constants \(c_1,c_2>0\) and a shared threshold \(n_0\) such that:

\[
c_1 f(n,m)\le T(n,m)\le c_2 f(n,m)
\]

for all sufficiently large valid parameter tuples in the stated domain.

It is not enough to prove a uniform upper bound and a lower bound that only holds when a parameter is specially chosen. Both sides of the \(\Theta\) bound must hold over the domain that the statement targets.

## 8. Uniform bounds and worst case over auxiliary parameters

One way to construct a uniform bound is to take the worst case over the auxiliary parameters.

Suppose \(D_n\) is a finite set of valid auxiliary parameter values. Let:

\[
T_{\max}(n)=\max_{\boldsymbol{\theta}\in D_n}
T(n,\boldsymbol{\theta}).
\]

If we prove:

\[
T_{\max}(n)\le C f(n)
\]

for all \(n\ge n_0\), we obtain an \(O(f(n))\) bound uniform across all auxiliary parameters in \(D_n\).

Conversely, if wanting to prove there is no uniform \(O(f(n))\) bound, one can find a sequence of valid inputs \((n_t,\boldsymbol{\theta}_t)\) such that the ratio:

\[
\frac{T(n_t,\boldsymbol{\theta}_t)}{f(n_t)}
\]

is unbounded as \(t\) increases. Then no common constant \(C\) exists for all inputs.

### 8.1. Example

With \(T(n,m)=nm\) and \(1\le m\le n\):

\[
T_{\max}(n)=\max_{1\le m\le n}nm=n^2.
\]

Therefore the worst-case bound over \(m\) is \(\Theta(n^2)\). If the algorithm has an additional condition making the case \(m=n\) impossible, the domain \(D_n\) must reflect that condition; one must not take the maximum over a domain wider than the specification.

### 8.2. When the parameter domain is infinite

If \(D_n\) is infinite, supremum can be used instead of maximum:

\[
T_{\mathrm{sup}}(n)=
\sup_{\boldsymbol{\theta}\in D_n}T(n,\boldsymbol{\theta}).
\]

If the supremum is infinite, there cannot be a finite bound solely in \(n\) over that entire domain. If the supremum is finite and bounded by \(C f(n)\), we have a uniform bound.

## 9. A uniform bound does not mean an average-case bound

A uniform bound requires the inequality to hold for all values of the auxiliary parameter in the domain. An average-case or expected bound only describes the cost after a distribution has been specified.

Suppose \(M\) is a random parameter and the time is \(T(n,M)\). The expected cost is:

\[
\mathbb{E}[T(n,M)]
=\sum_m \Pr(M=m)\,T(n,m).
\]

A small expectation does not guarantee every value \(m\) has a small cost. There may exist some rare values causing very large time, yet their contribution to the expectation is negligible if their probability is low enough.

Distinguish:

- **Uniform bound:** holds for all valid auxiliary parameters.
- **Worst-case bound:** takes the maximum value over the input or parameter domain.
- **Average/expected bound:** depends on the input distribution or random choices.
- **High-probability bound:** holds with probability at least a stated level.

An expected-case result should not be used in place of a uniform guarantee if the application requires a limit for every input.

## 10. Connection to randomized algorithms

For a randomized algorithm, the time can depend on both the input \(x\) and the random choices \(R\):

\[
T(x,R).
\]

We can study several types of guarantees:

1. Worst-case bound over both inputs and random choices.
2. Expected bound over \(R\), for each fixed input.
3. Uniform expected bound over inputs, meaning there exists a common constant for all inputs of size \(n\).
4. Uniform high-probability bound, where the failure probability is bounded for all valid inputs.

For example, a randomized hashing algorithm may have \(O(1)\) expected collisions per key under appropriate hash function assumptions. If wanting to guarantee \(O(n)\) expected total cost for every set of \(n\) keys, one must prove an expected bound with a common constant over all allowed key sets, under the hash-function selection model.

If the constant depends on the key set or input distribution, the result may only be a pointwise bound. Stating quantifiers explicitly helps avoid confusing expectation for one specific input with a guarantee for the entire class of inputs.

## 11. Connection to parameterized analysis

In parameterized analysis, a problem has total size \(n\) and a special parameter \(k\). An algorithm is fixed-parameter tractable (FPT) if its time has the form:

\[
T(n,k)=f(k)n^c,
\]

where \(c\) is a constant independent of \(k\), while \(f(k)\) depends only on \(k\).

For each fixed \(k\), this expression is polynomial in \(n\). However, the effective constant \(f(k)\) can grow very rapidly as \(k\) increases. Therefore:

- A bound polynomial in \(n\) for fixed \(k\) is not automatically a uniform polynomial bound in both \(n,k\).
- FPT allows a factor depending on \(k\), yet the exponent of \(n\) must be independent of \(k\).
- If \(k\) also grows with \(n\), that relationship needs to be substituted into \(f(k)n^c\) to evaluate the actual time.

### Example: T(n,k)=2^k n^2

For fixed \(k\), the time is \(O(n^2)\) in \(n\), yet the hidden constant contains \(2^k\).

If the parameter domain restricts \(k\le\log_2 n\), then:

\[
2^k n^2\le n\cdot n^2=n^3.
\]

On that domain, we have a uniform \(O(n^3)\) bound. However, if \(k\) is not bounded in terms of \(n\), one cannot drop \(2^k\) and assert uniform \(O(n^2)\).

This is why one must distinguish "polynomial when a parameter is held fixed" from "a uniform bound across all values of the parameter".

## 12. Hidden constants in practical algorithms

Constants in asymptotic notation can depend on factors fixed by the model, such as:

- Fixed-size data types.
- The chosen hardware or machine model.
- A configuration parameter held fixed in the problem.
- A length limit specified as a constant independent of input size.

However, if that factor is allowed to grow along with the input, it should not be silently folded into the constant.

For example, comparing two strings of maximum length \(L\) has bound \(O(L)\). If \(L\) is a fixed constant, the comparison can be treated as \(O(1)\) in terms of the number of strings \(n\). If \(L\) varies with the data, the time to sort \(n\) strings using a comparison-based algorithm must retain the length cost, with a simple worst-case bound of \(O(nL\log n)\).

A uniform bound must make clear whether \(L\) lies in a varying domain or is bounded by a fixed constant.

## 13. Uniform bounds for memory

Uniformity does not apply only to time. Suppose an algorithm has auxiliary memory:

\[
S(n,m)=n+m.
\]

On the domain \(m\le n\), we have:

\[
S(n,m)\le2n,
\]

so \(S(n,m)=O(n)\) uniformly for \(m\le n\). On an unbounded domain for \(m\), there is no uniform \(O(n)\) bound solely in \(n\).

If the algorithm uses a table of size \(k\) and a queue of maximum size \(n\), the auxiliary memory is \(O(n+k)\). Only when the specification guarantees \(k=O(n)\) can it simplify to uniform \(O(n)\).

For parallel algorithms, the number of workers \(p\) can also be a parameter. If each worker uses \(O(n)\) private memory, total memory can be \(O(pn)\). Only when \(p\) is bounded by a constant or has a specific relationship with \(n\) do we simplify in terms of \(n\).

## 14. Uniform bounds in I/O and parallel models

When multiple parameters vary together, I/O and communication costs also need to be stated uniformly.

### 14.1. I/O model

Suppose the data consists of \(N\) elements, internal memory holds \(M\) elements, and each transfer block has \(B\) elements. A sequential scan requires:

\[
\Theta(N/B)
\]

block transfers, assuming the data is stored contiguously, blocks are read sequentially, and internal memory holds at least one block.

If \(M\) or \(B\) also varies with the system, they must not be arbitrarily treated as constants. A uniform bound must specify the domain of tuples \((N,M,B)\), for instance \(1\le B\le M\le N\), and prove the constant does not depend on those valid values.

### 14.2. Parallel algorithms

Parallel running time usually depends on:

- \(W\): total amount of work.
- \(D\): depth or critical path.
- \(P\): number of processors.

An ideal bound is often written in terms of \(W/P+D\), yet practical guarantees also depend on scheduling, synchronization, and communication costs. If \(P\) is allowed to grow, costs related to \(P\) cannot be hidden in constants. The domain of \(P\) and execution model must be stated clearly when stating the bound.

## 15. How to check whether a bound is uniform

When given a statement like \(T(n,m)=O(f(n))\), perform the following steps:

1. **Identify which parameters are varying.** Distinguish the primary parameter, auxiliary parameters held fixed, and auxiliary parameters that can grow.
2. **Write the valid domain.** For example \(1\le m\le n\), \(m\le\log n\), or \(m\) independent of \(n\).
3. **Write out the quantifiers explicitly.** A pointwise bound has the form \(\forall m\,\exists C_m,n_m\); a uniform bound has the form \(\exists C,n_0\,\forall m\).
4. **Check hidden constants.** Look for whether the proof uses a coefficient depending on a varying parameter.
5. **Check the threshold.** A condition like \(n\ge m\) can cause the starting threshold to depend on \(m\).
6. **Find boundary cases of the domain.** Pick the largest or fastest-growing auxiliary parameter as a function of \(n\) to test the bound.
7. **Take the maximum if needed.** Consider \(T_{\max}(n)=\max_{\theta\in D_n}T(n,\theta)\) and analyze this single-variable function.
8. **Distinguish guarantees from averages.** If a bound is based on a distribution, explicitly state expectation or probability rather than calling it uniform.

If a common constant and threshold cannot be found, keep the parameters in the expression or replace them with the worst-case bound over the parameter domain.

## 16. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Holding \(m\) fixed and concluding the bound holds for all \(m\) | The constant or threshold may depend on \(m\) | Clarify whether the bound is pointwise or uniform |
| Folding an auxiliary parameter into the constant even though it grows with the input | The constant is no longer independent of size | Keep the parameter in the cost function or use a domain bound |
| Checking only the constant, omitting the threshold | Threshold \(n_0\) may depend on the auxiliary parameter | Check both \(C\) and \(n_0\) |
| Failing to state the parameter domain | Unclear which inputs the bound must hold for | Define \(D_n\) or the relationship between parameters |
| Using an expected bound as a bound for all inputs | Expectation does not limit every individual case | Distinguish expectation, worst case, and high-probability bounds |
| Proving a uniform upper bound but a lower bound for only one case | Not enough to conclude uniform \(\Theta\) | Prove both sides on the same domain |
| Calling a parameter "small" without a limit | Smallness is not guaranteed as the input varies | State a relation such as \(m\le\log n\) or \(m\le n^\alpha\) |
| Combining parameters and forgetting the combining condition | The new bound may hold only on a narrow domain | Record the relation clearly and re-check the domain |

## 17. Self-check exercises

### Exercise 1

Given \(T(n,m)=nm\). For each fixed \(m\), what is the bound in \(n\)? Is the \(O(n)\) bound uniform on the domain \(1\le m\le n\)?

**Answer:** For each fixed \(m\), \(T(n,m)=O(n)\) with constant \(C_m=m\). That bound is not uniform on \(1\le m\le n\), because choosing \(m=n\) gives \(T=n^2\). A uniform bound can be written as \(O(nm)\), or \(O(n^2)\) if using only \(n\) on this domain.

### Exercise 2

Given \(T(n,m)=n+m\). Prove the \(O(n)\) bound is uniform when \(1\le m\le n\).

**Answer:** From \(m\le n\), it follows that \(n+m\le2n\). Choose \(C=2\), \(n_0=1\), independent of \(m\). Therefore the bound is uniform.

### Exercise 3

Given \(T(n,m)=n+m\), yet \(m\) is unbounded in terms of \(n\). Why is there no uniform \(O(n)\) bound?

**Answer:** For any \(n\), one can choose \(m\) larger than \(Cn\) for any constant \(C\). Therefore no shared constant exists that bounds \(n+m\) by \(Cn\) across the entire domain.

### Exercise 4

Given \(T(n,k)=2^k n^2\). If \(k\le\log_2 n\), find a bound solely in terms of \(n\), uniform in \(k\).

**Answer:** Since \(2^k\le n\), we have \(T(n,k)\le n^3\). Therefore \(O(n^3)\) is a uniform bound on the domain \(k\le\log_2 n\).

### Exercise 5

An algorithm uses \(O(n+k)\) memory. What condition allows concluding \(O(n)\) uniform memory?

**Answer:** A guaranteed relationship such as \(k=O(n)\) is needed, with the constant in that relationship independent of the input. If \(k\) can grow faster than \(n\), \(k\) must be kept in the bound.

### Exercise 6

A randomized algorithm has expected time \(O(n)\) for each individual input. Does that automatically guarantee a uniform expected bound for all inputs of size \(n\)?

**Answer:** Not necessarily. The hidden constant may depend on the input. To have a uniform guarantee, a shared constant for all valid inputs of size \(n\) is required.

## 18. Conclusion

Asymptotic bounds with multiple parameters only have clear meaning when we specify which parameters are held fixed, which parameters are allowed to vary, and the valid input domain. A bound for each fixed parameter may use a constant or threshold depending on that parameter. A uniform bound requires both a shared constant and a shared threshold, independent of the varying parameters.

To state bounds accurately, write out the parameter domain explicitly, keep independent quantities in the cost function, and simplify only when there is a specified relationship. When a bound solely in terms of one primary size is needed, one can take the worst case over the auxiliary parameters. It is also necessary to distinguish uniform bounds from expected bounds, average-case bounds, and high-probability bounds. These steps ensure that \(O\), \(\Omega\), \(\Theta\) conclusions accurately reflect all inputs the algorithm is required to process.
