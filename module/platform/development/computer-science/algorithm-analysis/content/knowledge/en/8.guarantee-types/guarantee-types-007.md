# Per-operation guarantees versus whole-process guarantees

When evaluating a data structure or algorithm that processes many consecutive requests, the question “how long does each operation take?” differs from the question “how long does the whole sequence of operations take?”. An individual operation can be very expensive, yet occur only rarely; the remaining operations can be cheap. If we look only at the maximum cost of a single operation, we may overestimate the average cost of the whole process. Conversely, if we report only the total cost or average, we may overlook an operation with very high latency.

Proper analysis must clearly state whether the guarantee applies to each operation or to the whole sequence, which resource is measured, whether worst-case or expectation is considered, and by what rule the sequence of operations is chosen. This lesson presents how to distinguish these levels of guarantees, how to translate from per-operation cost to whole-process cost, and how to interpret results in algorithms that have infrequent expensive operations.

## 1. Learning Objectives

After the lesson, you can:

- Distinguish the cost of one operation, the total cost of a sequence of operations, and the average cost per operation.
- State a worst-case per-operation guarantee using clear quantifiers and conditions.
- Understand why an amortized guarantee applies to every valid sequence of operations even though an individual operation can be very expensive.
- Distinguish amortized analysis from probabilistic expectation analysis.
- Use the aggregate, accounting, and potential methods to prove total cost bounds.
- Convert per-step expectation bounds into whole-process expectation bounds when appropriate conditions hold.
- Distinguish expectation bounds from high-probability guarantees and maximum-latency guarantees.
- Choose suitable metrics when evaluating latency, throughput, memory, or I/O.
- Write reports that clearly state the scope and limitations of each type of guarantee.

## 2. Modeling a Sequence of Operations

Consider a data structure starting in state \(D_0\). It receives a sequence of \(m\) operations:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

After the \(i\)-th operation, the structure transitions from state \(D_{i-1}\) to \(D_i\). Let \(c_i\) be the actual cost of that operation under the chosen model. The total cost of the sequence is:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

If we care about the maximum latency of a single request, we also consider:

\[
C_{\max}(\sigma)=\max_{1\le i\le m}c_i.
\]

The actual average cost per operation is:

\[
C_{\mathrm{avg}}(\sigma)=\frac{C(\sigma)}{m}
\qquad(m>0).
\]

These quantities answer different questions:

| Quantity | Question | Usage example |
|---|---|---|
| \(c_i\) | How much does one specific operation cost? | Latency of a single insertion |
| \(C(\sigma)\) | How much does the entire sequence cost? | Total work of a processing session |
| \(C_{\max}(\sigma)\) | How much does the most expensive operation cost? | Peak latency or real-time requirement |
| \(C_{\mathrm{avg}}(\sigma)\) | On average, how much does each operation cost? | Average throughput of a batch of requests |

In analysis, \(c_i\) may depend on current size, operation content, and state \(D_{i-1}\). Therefore, the same type of operation can have different costs at different times.

### 2.1. The Measured Resource Must Be Stated Clearly

Cost can be:

- Number of primitive operations or comparisons.
- CPU time or wall-clock time.
- Bytes of memory in use or peak memory.
- Number of data block reads/writes.
- Total work across processors or parallel completion time.

An \(O(1)\) guarantee for operation count is not automatically an \(O(1)\) latency guarantee on a real machine. Similarly, linear total work does not mean peak memory is also linear or parallel running time is linear.

## 3. Per-Operation Worst-Case Guarantees

A per-operation worst-case guarantee states that every valid operation, in every permissible state, has cost not exceeding a given function.

For example, if every operation has cost:

\[
c_i\le a
\]

for a constant \(a>0\), then each operation has an \(O(1)\) worst-case guarantee.

More generally, if the state size prior to the \(i\)-th operation is \(n_i\), we can prove:

\[
c_i\le g(n_i)
\]

for every valid operation. This is a per-operation bound.

### 3.1. Deriving a Whole-Sequence Guarantee from Per-Operation Guarantees

If each operation has cost at most \(g(N)\) and every state in the sequence has size at most \(N\), then:

\[
C(\sigma)
=\sum_{i=1}^{m}c_i
\le
\sum_{i=1}^{m}g(N)
=mg(N).
\]

Therefore, an \(O(g(N))\) worst-case guarantee per operation implies an \(O(mg(N))\) worst-case total cost for a sequence of \(m\) operations.

If each operation has its own bound \(g(n_i)\), the more general conclusion is:

\[
C(\sigma)\le\sum_{i=1}^{m}g(n_i).
\]

One must not automatically replace every \(n_i\) with one \(N\) without proving that state size is always bounded by \(N\).

### 3.2. Example: Operations on a Stack

For a stack implemented with a linked list, if allocating one node is treated as a constant-time operation in the model, pushing and popping elements at the top can have \(O(1)\) worst-case cost.

If a sequence of \(m\) operations consists solely of pushing and popping at the top, total time is \(O(m)\). Here, the whole-sequence bound follows directly from the per-operation guarantee.

However, searching on a stack may need to traverse up to \(n\) nodes, so it has an \(O(n)\) worst-case bound. When a sequence mixes multiple operation types, one must sum the bounds of each type according to its occurrence count and corresponding state size.

## 4. Whole-Process Guarantees

A whole-process guarantee bounds the total cost of the entire sequence of operations. A typical statement form is:

\[
C(\sigma)\le F(m,n_0)
\]

for every valid sequence \(\sigma\) of length \(m\), starting from a state with size or initial condition \(n_0\).

This guarantee can hold even when no small bound exists for each individual operation.

If:

\[
C(\sigma)=O(m),
\]

then the actual average cost of the sequence is bounded by \(O(1)\) per operation:

\[
\frac{C(\sigma)}m=O(1).
\]

However, that does not mean every individual operation costs \(O(1)\). A few operations can cost \(\Theta(n)\), provided the total count and total cost of expensive operations are kept under control.

### 4.1. Total Cost and Peak Latency Are Different

From \(C(\sigma)=O(m)\), we know total cost is linear in the number of operations. Yet from that alone we cannot conclude:

\[
C_{\max}(\sigma)=O(1).
\]

A sequence could consist of \(m-1\) operations costing 1 and one operation costing \(m\). The total is still \(\Theta(m)\), the average is \(\Theta(1)\), yet the largest operation costs \(\Theta(m)\).

Therefore:

- Total-cost guarantees are useful when evaluating throughput or total resources.
- Per-operation guarantees are useful when latency of individual requests is bounded.
- High-probability guarantees are useful when needing to bound the probability of a large cost spike.

One should not use one type of guarantee to substitute for another.

## 5. Amortized Analysis: Worst-Case Bound for a Sequence, Not Per Step

Amortized analysis proves that the total cost of every valid sequence of operations is bounded. It does not rely on assuming operations occur according to a specific probability distribution.

If every sequence of \(m\) operations from the considered initial state satisfies:

\[
C(\sigma)\le am+b,
\]

with constants \(a,b\) independent of the sequence, then the average amortized cost per operation is:

\[
\frac{C(\sigma)}m\le a+\frac bm=O(1)
\]

when \(m\) is sufficiently large.

The phrase “\(O(1)\) amortized cost per operation” is a shorthand expression for a total guarantee over the sequence. It does not claim that every individual execution of the operation has \(O(1)\) actual cost.

### 5.1. Example: Appending Elements to a Dynamic Array

A dynamic array has capacity \(C\) and currently holds \(n\) elements. When \(n<C\), appending an element only requires writing the new element. When the array is full, the structure allocates a new array of double capacity, copies the \(n\) old elements, and then writes the new element.

Suppose the array starts empty with initial capacity 1. Consider \(m\) consecutive append operations.

- Each append writes one new element, totaling \(m\) writes.
- When expanding, the numbers of copied elements are \(1,2,4,8,\ldots\).
- The total number of copied elements is less than a geometric series summing to less than \(2m\).

Thus the total number of writes and copies is less than a constant multiple of \(m\), for instance:

\[
C(m)<m+2m=3m.
\]

Hence:

\[
C(m)=O(m),
\]

so the amortized cost of an append is \(O(1)\).

However, if the array is currently full with \(n\) elements, the next append must copy \(n\) elements. The cost of that specific operation is \(\Theta(n)\). We have two simultaneously true statements:

- The worst-case cost of a single append is \(\Theta(n)\) in the current array size.
- The amortized cost of each append in any sequence from the stated initial state is \(O(1)\).

### 5.2. Understanding Through a Sequence of Operations

Suppose capacities are successively 1, 2, 4, 8, and 16. The appends that fill the array trigger copy bursts of growing scale. The operations between two expansions only write the new element.

An expansion operation can take a lot of time, yet the spacing between expansions also grows exponentially. The total number of elements to copy across the entire sequence remains only \(O(m)\).

The essential point is analyzing the total work of the entire sequence, rather than taking the cost of one expansion and multiplying it by the number of operations.

## 6. Three Methods for Proving Amortized Bounds

There are three commonly used approaches: the aggregate method, accounting method, and potential method. They are different ways of proving the same objective: bounding the total actual cost of every valid sequence of operations.

### 6.1. Aggregate Method

The aggregate method directly computes:

\[
C(\sigma)=\sum_{i=1}^{m}c_i
\]

and finds an upper bound in terms of \(m\).

For example, in a stack supporting push, pop one element, and pop multiple elements:

- Each push puts one element onto the stack.
- Pop-one removes at most one element.
- Pop-multiple removes at most \(k\) elements, or until the stack is empty.

An element can only be inserted by one push and removed at most once. In a sequence of \(m\) operations starting from an empty stack, the total number of element removals does not exceed the number of pushes, which is at most \(m\).

Therefore, the total cost of all pop-one or pop-multiple operations is \(O(m)\). The total number of pushes is also at most \(m\). The total cost of the entire sequence is \(O(m)\), even though a single pop-multiple can remove \(\Theta(k)\) elements.

If the stack initially has \(n_0\) elements, they must be accounted for as well: the total number of removals does not exceed \(n_0\) plus the number of pushes. The total bound is then \(O(m+n_0)\).

### 6.2. Accounting Method

The accounting method assigns an amortized fee to each operation type. The fee may exceed the actual cost of cheap operations; the surplus is stored as credit to pay for future expensive operations.

Consider an initially empty stack supporting push, pop-one, and pop-multiple. Suppose a push costs 2 actual units (one unit for the call and one unit for the new element); a pop costs one unit for the call plus one unit for each element removed.

- For push, charge an amortized fee of 3 units: two units pay the actual cost, and one unit is saved as credit on the new element.
- For pop-one or pop-multiple, charge one unit for the call cost. Each removed element uses the credit attached to it to pay the removal cost.

Each element is pushed exactly once and removed at most once. Therefore, the credit attached to an element is always enough to pay for removing it; the balance is non-negative. If the sequence has \(m\) operations, total amortized fees are at most \(3m\), so total actual cost is \(O(m)\), even though a single pop-multiple can cost \(\Theta(n)\).

This proof approach requires clearly describing which actual cost is paid immediately, where credit is stored, and which operation consumes credit.

### 6.3. Potential Method

The potential method assigns each state \(D_i\) a value \(\Phi(D_i)\), representing accumulated work or credit available for future use.

Let \(c_i\) be the actual cost and \(\widehat c_i\) be the amortized cost of the \(i\)-th operation. Define:

\[
\widehat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Summing from operation 1 to \(m\):

\[
\sum_{i=1}^{m}\widehat c_i
=
\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\]

Hence:

\[
C(\sigma)
=
\sum_{i=1}^{m}\widehat c_i
+\Phi(D_0)-\Phi(D_m).
\]

If \(\Phi(D)\ge0\) for all reachable states and initial potential \(\Phi(D_0)\) is bounded by a constant or known function, then:

\[
C(\sigma)
\le
\sum_{i=1}^{m}\widehat c_i+\Phi(D_0).
\]

Therefore, if each amortized cost is upper-bounded by a constant \(a\), total actual cost is:

\[
C(\sigma)\le am+\Phi(D_0)=O(m)
\]

when initial potential is constant.

The meaning of the formula is that cheap operations can increase potential, while expensive operations can consume accumulated potential. The proof must choose \(\Phi\) so that it stays non-negative or has a controlled lower bound, while the amortized costs are easy to bound.

## 7. Per-Operation Expectation Guarantees

For randomized algorithms, the cost of an operation can be a random variable. Instead of requiring a bound for every random outcome, we can prove that the expected cost of the operation is bounded.

A typical statement is:

\[
\mathbb{E}[c_i]\le g(n_i).
\]

Expectation is computed under the stated source of randomness, such as the algorithm's random choices or an input distribution. It must be clearly identified what probability is taken over.

Let \(\mathcal H_{i-1}\) be the entire history before the \(i\)-th operation, consisting of chosen operations, observed states, and revealed random outcomes. If at every step \(i\), the conditional expectation given that history satisfies:

\[
\mathbb{E}[c_i\mid\mathcal H_{i-1}]
\le a,
\]

then taking expectations on both sides and using linearity of expectation gives:

\[
\begin{aligned}
\mathbb{E}[C(\sigma)]
&=\mathbb{E}\left[\sum_{i=1}^{m}c_i\right]\\
&=\sum_{i=1}^{m}\mathbb{E}[c_i]\\
&\le am.
\end{aligned}
\]

Thus total expected cost is \(O(m)\).

Linearity of expectation does not require costs to be independent. However, to claim a bound at every step in an interactive process, one must verify whether the probability condition still holds given the history and how the next operation is chosen.

### 7.1. Expectation Is Not a Guarantee for Individual Runs

If \(\mathbb{E}[c_i]=O(1)\), some runs can still have very large cost. Small expectation only bounds the average under the chosen probability distribution.

For example, an operation costs 1 with probability \(1-1/n\) and costs \(n\) with probability \(1/n\). The expectation is:

\[
\mathbb{E}[c]
=
1\left(1-\frac1n\right)
+n\left(\frac1n\right)
=2-\frac1n
=O(1).
\]

Even so, with probability \(1/n\) the operation still costs \(n\) units. One cannot deduce an \(O(1)\) worst-case bound from an \(O(1)\) expectation.

## 8. Whole-Process Expectation Guarantees

An analysis can directly prove:

\[
\mathbb{E}[C(\sigma)]\le F(m,n_0).
\]

This is a guarantee for total expected cost. If suitable per-step expectation bounds exist, we can sum them as in the previous section. Yet sometimes the algorithm's dependence structure makes a whole-process analysis more convenient.

One must distinguish:

- **Per-operation expectation:** average cost of a single step under a probability model.
- **Whole-sequence expectation:** average total cost of \(m\) steps.
- **Amortized:** total bound for every valid sequence of operations, without needing to average over probability.

An algorithm can have \(O(1)\) amortized cost per operation even when completely deterministic. Another algorithm can have \(O(1)\) expected cost per operation thanks to randomness. These two conclusions rest on two different kinds of reasoning.

### 8.1. When the Operation Sequence Depends on Random Outcomes

In a randomized data structure, a user can choose the next operation based on observed outcomes. In that case, proving expectation only for a single operation on a fixed initial state may not suffice.

A stronger formulation is to prove a conditional expectation bound for every valid history. If:

\[
\mathbb{E}[c_i\mid\mathcal H_{i-1}]\le a
\]

where \(\mathcal H_{i-1}\) is the entire history before operation \(i\), then total expectation still does not exceed \(am\). If the bound holds only for a fixed sequence chosen beforehand, that limitation must be disclosed and not extended to all adaptive operation-selection strategies.

## 9. Whole-Process High-Probability Guarantees

An expectation bound does not tell what the probability is that total cost exceeds a specific threshold. In some systems, we need a high-probability guarantee:

\[
\Pr(C(\sigma)\le F(m,n,\delta))\ge1-\delta,
\]

where \(\delta\) is the allowable failure probability.

This statement says that with probability at least \(1-\delta\), total cost lies below threshold \(F\). It differs from an expectation statement:

\[
\mathbb{E}[C(\sigma)]\le F.
\]

A small expectation does not automatically give a very small exceedance probability. Obtaining a high-probability bound usually requires additional information about the distribution, independence, degree of dependence, or bounds on individual random variables.

### 9.1. Using Markov to Obtain a Simple Probabilistic Bound

If \(C\ge0\), Markov's inequality gives:

\[
\Pr(C\ge t)\le\frac{\mathbb{E}[C]}{t}
\qquad(t>0).
\]

If \(\mathbb{E}[C]\le am\), choosing \(t=am/\delta\) gives:

\[
\Pr\left(C\ge\frac{am}{\delta}\right)\le\delta.
\]

This is a high-probability guarantee derived from expectation, though it can be quite loose. To get thresholds closer to the expectation with very small failure probabilities, stronger bounds and corresponding assumptions are usually needed.

### 9.2. Do Not Confuse High Probability with All Cases

A high-probability guarantee still allows a rare set of cases with cost exceeding the threshold. If a system needs an absolute limit on the latency of every single request, a high-probability guarantee may not meet the requirement.

It must be clearly stated whether the failure probability applies to:
- An individual operation.
- The total cost of an entire session.
- All operations within a time window.
- A fixed sequence or every sequence selectable based on history.

## 10. Latency and Throughput Guarantees

In request-serving systems, users typically care about both how long one request waits and how many requests complete within a time interval.

- **Latency:** the time a request or operation takes to complete.
- **Throughput:** the number of requests or operations completed per unit time.
- **Total session time:** the time to complete an entire sequence or batch of requests.

A data structure with \(O(1)\) amortized cost per operation can have good average throughput, yet still have an array-expansion operation costing \(\Theta(n)\). If that operation lies on a synchronous request-handling path, users may experience a sudden slow spike.

When real-time guarantees or tail-latency limits are needed, maximum cost or latency percentiles must be analyzed, not just total amortized cost.

For example, if a session has \(m\) requests and total time is \(O(m)\), average time per request is \(O(1)\). However, this result does not guarantee that every request completes in constant time.

## 11. Memory and I/O Guarantees in a Sequence

The distinction between per-operation and whole-process does not apply only to time.

### 11.1. Memory

One must distinguish:

- Auxiliary memory used during a single operation.
- Peak memory during a single operation.
- Peak memory of the entire session.
- Total amount of memory allocated across the entire session.

An operation can allocate a large region and immediately free it. Total allocation can be large even when peak memory is low. Conversely, many small regions coexisting simultaneously can drive peak memory high.

An \(O(1)\) auxiliary memory guarantee per operation does not necessarily imply \(O(1)\) whole-session memory, if operations accumulate data without freeing it. One must specify exactly which state is retained across steps.

### 11.2. I/O

An operation may perform one block read, yet an entire session may read millions of blocks. If the cost per operation is bounded by \(g(B,M)\), total I/O of \(m\) operations is bounded by the sum of per-step bounds, provided parameters and states are modeled properly.

With buffering, a logical operation may not trigger I/O immediately; many operations are batched into a single block write. In that case, one must distinguish the number of logical operations, number of I/O calls, and number of blocks actually transferred over the whole session.

### 11.3. Parallel Processing

In parallel algorithms, total work must be separated from completion time (span or parallel time). A bound on the work of each task does not automatically yield a whole-system time bound if resource contention, synchronization, or communication exists.

Similarly, a total work guarantee of \(O(m)\) does not mean the latency of every request is \(O(1)\). One must specify which quantity is summed and which quantity is optimized.

## 12. Comparing Types of Guarantees

| Guarantee type | Typical statement | Allows an expensive operation? | Basis |
|---|---|---|---|
| Per-operation worst case | \(c_i\le g(n_i)\) for all operations | Yes, if \(g(n_i)\) is large; yet bounded by \(g\) | All valid states and operations |
| Whole-sequence worst case | \(C(\sigma)\le F(m,n_0)\) for all sequences | Yes | All valid sequences |
| Amortized | \(C(\sigma)=O(m)\) for all sequences from initial state | Yes, can be very expensive | Aggregate, accounting, or potential proof |
| Per-operation expectation | \(\mathbb E[c_i]\le g(n_i)\) | Yes, due to rare cases | Stated probability distribution |
| Whole-sequence expectation | \(\mathbb E[C(\sigma)]\le F(m,n_0)\) | Yes | Expectation over the entire process |
| High probability | \(\Pr(C(\sigma)\le F)\ge1-\delta\) | Yes, within failure probability \(\delta\) | Probability bound and distribution assumptions |
| Maximum latency | \(c_i\le L_{\max}\) for all requests | Does not exceed stated threshold | Per-operation bound or system limit |

Multiple statements can hold simultaneously for one algorithm, yet they cannot replace one another. When publishing results, clearly write the guarantee type and corresponding quantifiers: “for all operations”, “for all sequences”, “in expectation”, or “with probability at least”.

## 13. How to Read a Claim of “O(1) per Operation”

The phrase “\(O(1)\) per operation” can carry several meanings:

1. **Per-operation worst case:** every individual operation costs at most a constant.
2. **Amortized:** the total cost of any sequence of \(m\) operations is \(O(m)\).
3. **Expected:** the expected cost of an operation is constant under a probability model.
4. **Empirical average:** the average measurement on a specific test set is roughly constant.

These four statements differ in strength and scope. A rigorous report must specify which meaning it uses.

For example, with a dynamic array:

- “Appending an element has \(O(1)\) worst-case time” is false when including copying costs during expansion.
- “Appending an element has \(O(1)\) amortized cost” is true under the doubling capacity strategy and stated starting condition.
- “Measured average time is nearly constant” describes only the test set, not an amortized or expectation proof.

## 14. Workflow for Constructing a Clear Guarantee

When analyzing an algorithm that processes a sequence of operations, follow this sequence:

1. **Identify operations and states.** Describe operation types, pre/post states, and validity conditions.
2. **Select the resource.** Count operations, time, memory, I/O, work, or span.
3. **Define per-step cost.** Let \(c_i\) be the actual cost of the \(i\)-th operation.
4. **Choose guarantee scope.** Do we need to bound each operation, total sequence, expectation, high probability, or peak latency?
5. **State quantifiers and assumptions.** Can the sequence be any valid sequence or is it fixed beforehand? Is there randomness? Is there an adaptive adversary?
6. **Prove per-step bounds if applicable.** If \(c_i\le g(n_i)\), sum the bounds to get the total.
7. **If using amortization, prove the total directly.** Choose the aggregate, accounting, or potential method and check initial conditions.
8. **If using expectation, state the randomness source.** Check conditional expectation when the operation sequence depends on history.
9. **If using high probability, state \(\delta\).** Present the threshold and failure probability.
10. **Report both total and peak when needed.** Do not use average cost to substitute for per-operation latency limits.

## 15. Common Pitfalls

- **Inferring \(O(1)\) per operation from \(O(m)\) total.** Some operations can still be very expensive.
- **Inferring \(O(m)\) total merely from an average operation in one run.** One must prove it for all sequences or clearly state a probability distribution.
- **Confusing amortization with expectation.** Amortization is a total bound for all valid sequences; expectation averages over randomness.
- **Ignoring initial state.** The total bound may contain initial cost or initial potential.
- **Not counting occurrences of expensive operations.** A rare expensive operation can still make total cost large if its occurrence count has not been bounded.
- **Using linearity of expectation while forgetting conditions.** Expectations add linearly, yet the distribution and how the sequence is chosen must be properly specified.
- **Equating expectation with high probability.** Small expectation does not automatically guarantee every run or most sessions fall below a specific threshold.
- **Ignoring peak latency.** A session with linear total time can still contain a slow request.
- **Mixing resource types.** Total operations, peak memory, I/O count, and wall-clock time are different quantities.
- **Not stating the adversary model.** Guarantees for fixed sequences may not apply to sequences chosen adaptively based on random outcomes.
- **Reporting empirical measurements as a theorem.** The mean of a test set does not prove a bound for all sequences or all inputs.

## 16. Self-Check Exercises

### Exercise 1: Does a Linear Total Imply Constant Per Operation?

A sequence of \(m\) operations has total cost \(C(\sigma)=O(m)\). Can we conclude every operation in the sequence costs \(O(1)\)?

**Solution.** No. For example, there can be \(m-1\) operations costing 1 and one operation costing \(m\). The total cost is \(2m-1=O(m)\), yet the last operation costs \(\Theta(m)\). A total bound is not a per-operation bound.

### Exercise 2: From Per-Operation Bounds to a Whole-Sequence Bound

Each operation in a sequence has worst-case cost \(O(\log n)\), and the state always has size at most \(n\). Find a total bound for \(m\) operations.

**Solution.** Each operation costs \(O(\log n)\), so:

\[
C(\sigma)=\sum_{i=1}^{m}c_i=O(m\log n).
\]

This is the worst-case total bound of the sequence.

### Exercise 3: Dynamic Array

A dynamic array doubles capacity when full. Why can an append cost \(\Theta(n)\), yet \(m\) consecutive appends cost only \(O(m)\)?

**Solution.** When the array is full with \(n\) elements, the next append must copy \(n\) elements so its individual cost is \(\Theta(n)\). However, expansions happen at capacities 1, 2, 4, 8, ...; the total number of copied elements is less than a geometric series summing to \(O(m)\). Adding \(m\) writes of new elements gives a total of \(O(m)\), i.e., \(O(1)\) amortized cost per append.

### Exercise 4: Amortized or Expected?

A deterministic algorithm has an operation that is occasionally very expensive, yet every sequence of \(m\) operations has total cost \(O(m)\). Which type of guarantee is this?

**Solution.** This is an amortized guarantee. It applies to every valid sequence of operations under the initial condition and requires no probability assumptions.

### Exercise 5: Per-Step Expectation

For every step \(i\), it is known that \(\mathbb E[c_i]\le5\). Bound the expected total cost of \(m\) operations. Do the \(c_i\) need to be independent?

**Solution.**

\[
\mathbb E\left[\sum_{i=1}^{m}c_i\right]
=\sum_{i=1}^{m}\mathbb E[c_i]
\le5m.
\]

Costs do not need to be independent to use linearity of expectation. However, if the operation sequence is chosen adaptively, one must ensure per-step expectation bounds still hold under the corresponding history conditioning.

### Exercise 6: Total Expectation and High Probability

Given total cost \(C\ge0\) with expectation at most \(100\). Use Markov to bound the probability \(C\ge1000\).

**Solution.**

\[
\Pr(C\ge1000)
\le\frac{\mathbb E[C]}{1000}
\le\frac{100}{1000}=0.1.
\]

This is a probability bound, not an exact probability. It also does not prove \(C\le1000\) in every run.

### Exercise 7: Choosing Guarantees for Interactive Systems

A data structure has \(O(1)\) amortized cost per operation, yet a single resize can copy millions of elements. If the system needs to bound the wait time of individual requests, is the amortized guarantee enough?

**Solution.** Not yet. Amortization bounds the total cost of the sequence and supports average throughput. It does not bound the maximum cost of a single operation. A per-operation latency bound, a design spreading the resize across multiple steps, or another mechanism meeting the latency requirement is needed.

## 17. Conclusion

Per-operation guarantees and whole-process guarantees are two different views of cost. Per-operation worst-case bounds control the latency of each step; total bounds control the work of the entire sequence. Amortized analysis proves a total bound for all valid sequences, whereas expectation analysis averages under a probability model. High-probability guarantees add information about exceedance likelihood, while maximum latency serves requirements needing bounded responsiveness.

When reporting a result, state clearly which cost is measured, whether the guarantee applies to one operation or the whole sequence, how the sequence is chosen, and which probabilistic assumptions are used. A good average bound does not replace a peak-latency bound; an expectation bound does not replace a worst-case guarantee; and an amortized bound does not mean every operation is cheap. Properly distinguishing these scopes helps evaluate algorithms more accurately and select the guarantee fitting the system's goals.
